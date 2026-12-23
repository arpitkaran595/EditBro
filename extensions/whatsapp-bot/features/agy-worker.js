import { spawn } from 'child_process';
import fs from 'fs';

const DEFAULT_MAX_WARM_TURNS = 80;

const TOOL_LABELS = {
  run_command: '⚡ Running command',
  view_file: '📄 Reading file',
  read_file: '📄 Reading file',
  write_to_file: '✏️ Writing file',
  write_file: '✏️ Writing file',
  replace_file_content: '✏️ Editing file',
  multi_replace_file_content: '✏️ Editing file',
  edit_file: '✏️ Editing file',
  find_by_name: '🔍 Searching files',
  grep_search: '🔍 Searching codebase',
  list_dir: '📁 Checking folder',
  search_web: '🌐 Searching web',
  read_url_content: '🌐 Reading webpage',
  generate_image: '🎨 Generating image',
  browser_subagent: '🌐 Browsing web',
  invoke_subagent: '🧠 Delegating subtask',
};

export function formatToolLabel(toolName) {
  if (!toolName) return '⚙️ Working';
  if (TOOL_LABELS[toolName]) return TOOL_LABELS[toolName];
  const clean = String(toolName).replace(/_/g, ' ').trim();
  return `⚙️ ${clean.charAt(0).toUpperCase()}${clean.slice(1)}`;
}

export function createAgyWorkerManager({
  getExecutable,
  defaultCwd,
  skipPermissions = true,
  defaultModel = 'gemini-4-neon-low',
  taskTimeoutMs = 1800000,
  maxWarmTurns = DEFAULT_MAX_WARM_TURNS,
}) {
  let currentModel = defaultModel;
  let warmProc = null; // { child, ready, readyPromise, resolveReady, rejectReady, turns, conversationId, busy, currentTurn, dead, stdoutBuf, stderrBuf }
  let respawnTimer = null;

  function buildArgs({ model, conversationId, streamInput }) {
    const args = [];
    if (conversationId) {
      args.push('-r', conversationId);
    }
    if (streamInput) {
      args.push('--input-format', 'stream-json');
    }
    args.push('--output-format', 'stream-json');
    if (model) {
      args.push('--model', model);
    }
    if (skipPermissions) {
      args.push('--dangerously-skip-permissions');
    }
    return args;
  }

  function resolveCwd(cwd) {
    if (cwd && fs.existsSync(cwd)) return cwd;
    if (defaultCwd && fs.existsSync(defaultCwd)) return defaultCwd;
    return process.cwd();
  }

  function handleStreamLine(procState, line) {
    if (!line.trim()) return;
    let obj;
    try {
      obj = JSON.parse(line);
    } catch {
      return;
    }

    if (obj.event === 'init') {
      procState.conversationId = obj.conversation_id || procState.conversationId || '';
      if (!procState.ready) {
        procState.ready = true;
        console.log(
          `[AgyWorker] Warm session ready (model=${procState.model}, conv=${procState.conversationId.slice(0, 8)})`
        );
        procState.resolveReady?.();
      }
      return;
    }

    const turn = procState.currentTurn;
    if (!turn) return;

    if (obj.event === 'step_update' && obj.step_update) {
      const su = obj.step_update;
      if (su.step_type === 'tool' && su.tool_name) {
        turn.onTool?.(su.tool_name, su.state);
      } else if (su.step_type === 'agent_response' && typeof su.text_delta === 'string' && su.text_delta) {
        turn.streamedText += su.text_delta;
        turn.onDelta?.(turn.streamedText);
      }
      return;
    }

    if (obj.event === 'result' && obj.result) {
      const res = obj.result;
      const finishedTurn = procState.currentTurn;
      procState.currentTurn = null;
      procState.busy = false;
      procState.turns += 1;
      clearTimeout(finishedTurn.timer);

      if (res.status === 'SUCCESS') {
        finishedTurn.resolve({
          ok: true,
          response: (res.response || finishedTurn.streamedText || '').trim(),
          durationSec: res.duration_seconds || 0,
          usage: res.usage || null,
          conversationId: res.conversation_id || procState.conversationId,
        });
      } else {
        finishedTurn.resolve({
          ok: false,
          error: res.error || res.status || 'Unknown Antigravity error',
          response: (res.response || '').trim(),
        });
      }

      // Recycle worker cleanly after maxWarmTurns to keep context fast & lean
      if (procState === warmProc && procState.turns >= maxWarmTurns) {
        console.log(`[AgyWorker] Recycling warm session after ${procState.turns} turns...`);
        recycleWarm();
      }
    }
  }

  function spawnWarm(model = currentModel) {
    if (respawnTimer) {
      clearTimeout(respawnTimer);
      respawnTimer = null;
    }

    const exe = getExecutable();
    const args = buildArgs({ model, streamInput: true });
    const cwd = resolveCwd(defaultCwd);

    let resolveReady;
    let rejectReady;
    const readyPromise = new Promise((res, rej) => {
      resolveReady = res;
      rejectReady = rej;
    });

    console.log(`[AgyWorker] Pre-warming persistent session (${model})...`);
    const child = spawn(exe, args, {
      cwd,
      windowsHide: true,
      stdio: ['pipe', 'pipe', 'pipe'],
    });

    const state = {
      child,
      model,
      ready: false,
      readyPromise,
      resolveReady,
      rejectReady,
      turns: 0,
      conversationId: '',
      busy: false,
      currentTurn: null,
      dead: false,
      stdoutBuf: '',
      stderrBuf: '',
    };

    warmProc = state;

    child.stdout.on('data', (chunk) => {
      state.stdoutBuf += chunk.toString();
      const lines = state.stdoutBuf.split(/\r?\n/);
      state.stdoutBuf = lines.pop() || '';
      for (const line of lines) {
        handleStreamLine(state, line);
      }
    });

    child.stderr.on('data', (chunk) => {
      const txt = chunk.toString();
      state.stderrBuf = (state.stderrBuf + txt).slice(-4000);
    });

    child.on('error', (err) => {
      state.dead = true;
      if (!state.ready) {
        state.rejectReady?.(err);
      }
      if (state.currentTurn) {
        const t = state.currentTurn;
        state.currentTurn = null;
        state.busy = false;
        clearTimeout(t.timer);
        t.resolve({ ok: false, error: `Could not start Antigravity CLI (${exe}): ${err.message}` });
      }
      if (warmProc === state) warmProc = null;
    });

    child.on('close', (code) => {
      state.dead = true;
      if (!state.ready) {
        state.rejectReady?.(new Error(state.stderrBuf.trim() || `Warm worker exited before init (code ${code})`));
      }
      if (state.currentTurn) {
        const t = state.currentTurn;
        state.currentTurn = null;
        state.busy = false;
        clearTimeout(t.timer);
        if (t.cancelled) {
          t.resolve({ ok: false, cancelled: true, error: 'Cancelled' });
        } else if (t.timedOut) {
          t.resolve({ ok: false, timedOut: true, error: `Task timed out after ${Math.round(taskTimeoutMs / 1000)}s.` });
        } else {
          t.resolve({
            ok: false,
            error: state.stderrBuf.trim() || `Worker exited unexpectedly (code ${code})`,
          });
        }
      }
      if (warmProc === state) {
        warmProc = null;
        // Auto pre-warm replacement cleanly after a short delay
        respawnTimer = setTimeout(() => {
          if (!warmProc) {
            spawnWarm(currentModel).catch(() => {});
          }
        }, 1500);
      }
    });

    // Guard against hanging init
    const initTimeout = setTimeout(() => {
      if (!state.ready && !state.dead) {
        state.rejectReady?.(new Error('Warm worker init timed out (25s).'));
        try {
          child.kill();
        } catch {}
      }
    }, 25000);

    readyPromise.finally(() => clearTimeout(initTimeout));

    return readyPromise;
  }

  function recycleWarm() {
    const old = warmProc;
    warmProc = null;
    if (old && !old.dead) {
      try {
        old.child.kill();
      } catch {}
    }
    spawnWarm(currentModel).catch((err) => {
      console.error('[AgyWorker] Pre-warm failed:', err.message);
    });
  }

  function warmUp() {
    if (warmProc && !warmProc.dead) return warmProc.readyPromise;
    return spawnWarm(currentModel).catch((err) => {
      console.error('[AgyWorker] Initial warm-up failed:', err.message);
    });
  }

  function setModel(model) {
    currentModel = model;
    recycleWarm();
  }

  function getModel() {
    return currentModel;
  }

  function getStatus() {
    return {
      model: currentModel,
      warmReady: Boolean(warmProc && warmProc.ready && !warmProc.dead),
      warmBooting: Boolean(warmProc && !warmProc.ready && !warmProc.dead),
      warmTurns: warmProc?.turns || 0,
      busy: Boolean(warmProc?.busy),
    };
  }

  function resetSession() {
    recycleWarm();
  }

  /**
   * Run a prompt on the persistent warm worker (0ms cold start once warmed).
   * Returns { promise, cancel }.
   */
  function runWarmTurn({ buildFirstTurnPrompt, userMessage, onTool, onDelta }) {
    let cancelled = false;
    let activeState = null;

    const promise = (async () => {
      try {
        if (!warmProc || warmProc.dead) {
          await spawnWarm(currentModel);
        } else if (!warmProc.ready) {
          await warmProc.readyPromise;
        }
      } catch (err) {
        return { ok: false, error: err.message };
      }

      if (cancelled) return { ok: false, cancelled: true };

      const state = warmProc;
      if (!state || state.dead) {
        return { ok: false, error: 'Antigravity worker unavailable.' };
      }
      if (state.busy) {
        return { ok: false, error: 'Worker is already busy.' };
      }

      activeState = state;
      state.busy = true;

      const isFirstTurn = state.turns === 0;
      const content = isFirstTurn && buildFirstTurnPrompt ? buildFirstTurnPrompt(userMessage) : userMessage;

      return new Promise((resolve) => {
        const turn = {
          resolve,
          onTool,
          onDelta,
          streamedText: '',
          cancelled: false,
          timedOut: false,
          timer: null,
        };

        turn.timer = setTimeout(() => {
          turn.timedOut = true;
          try {
            state.child.kill();
          } catch {}
        }, taskTimeoutMs);

        state.currentTurn = turn;

        const payload = JSON.stringify({ event: 'user', message: { content } }) + '\n';
        try {
          state.child.stdin.write(payload);
        } catch (err) {
          clearTimeout(turn.timer);
          state.currentTurn = null;
          state.busy = false;
          resolve({ ok: false, error: `Failed to write to worker: ${err.message}` });
        }
      });
    })();

    const cancel = () => {
      cancelled = true;
      const st = activeState || warmProc;
      if (st?.currentTurn) {
        st.currentTurn.cancelled = true;
      }
      if (st && !st.dead) {
        try {
          st.child.kill();
        } catch {}
      }
    };

    return { promise, cancel };
  }

  /**
   * Run a one-off stream-json task (for custom cwd, resumed conversationId, or one-off deep model).
   * Still supports live tool updates and token streaming!
   */
  function runOneOff({ prompt, cwd, conversationId, model, onTool, onDelta }) {
    const exe = getExecutable();
    const useModel = model || currentModel;
    // Pass prompt via stream-json stdin instead of -p CLI arg to avoid Windows 32KB ENAMETOOLONG limit!
    const args = buildArgs({ model: useModel, conversationId, streamInput: true });

    const child = spawn(exe, args, {
      cwd: resolveCwd(cwd),
      windowsHide: true,
      stdio: ['pipe', 'pipe', 'pipe'],
    });

    try {
      child.stdin.write(`${JSON.stringify({ prompt })}\n`);
      child.stdin.end();
    } catch {}

    let stdoutBuf = '';
    let stderrBuf = '';
    let streamedText = '';
    let settled = false;
    let timedOut = false;
    let cancelled = false;
    let finalResult = null;

    const promise = new Promise((resolve) => {
      const done = (val) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        resolve(val);
      };

      const timer = setTimeout(() => {
        timedOut = true;
        try {
          child.kill();
        } catch {}
      }, taskTimeoutMs);

      child.stdout.on('data', (chunk) => {
        stdoutBuf += chunk.toString();
        const lines = stdoutBuf.split(/\r?\n/);
        stdoutBuf = lines.pop() || '';
        for (const line of lines) {
          if (!line.trim()) continue;
          let obj;
          try {
            obj = JSON.parse(line);
          } catch {
            continue;
          }
          if (obj.event === 'step_update' && obj.step_update) {
            const su = obj.step_update;
            if (su.step_type === 'tool' && su.tool_name) {
              onTool?.(su.tool_name, su.state);
            } else if (su.step_type === 'agent_response' && typeof su.text_delta === 'string' && su.text_delta) {
              streamedText += su.text_delta;
              onDelta?.(streamedText);
            }
          } else if (obj.event === 'result' && obj.result) {
            finalResult = obj.result;
          }
        }
      });

      child.stderr.on('data', (chunk) => {
        stderrBuf = (stderrBuf + chunk.toString()).slice(-4000);
      });

      child.on('error', (err) => {
        done({ ok: false, error: `Could not start Antigravity CLI (${exe}): ${err.message}` });
      });

      child.on('close', (code) => {
        if (cancelled) return done({ ok: false, cancelled: true, error: 'Cancelled' });
        if (timedOut) {
          return done({
            ok: false,
            timedOut: true,
            error: `Task timed out after ${Math.round(taskTimeoutMs / 1000)}s.`,
          });
        }
        if (finalResult && finalResult.status === 'SUCCESS') {
          return done({
            ok: true,
            response: (finalResult.response || streamedText || '').trim(),
            durationSec: finalResult.duration_seconds || 0,
            usage: finalResult.usage || null,
          });
        }
        if (code === 0 && streamedText.trim()) {
          return done({ ok: true, response: streamedText.trim() });
        }
        done({
          ok: false,
          error: finalResult?.error || stderrBuf.trim() || `Task stopped (exit code ${code})`,
        });
      });
    });

    const cancel = () => {
      cancelled = true;
      try {
        child.kill();
      } catch {}
    };

    return { promise, cancel };
  }

  function shutdown() {
    if (respawnTimer) {
      clearTimeout(respawnTimer);
      respawnTimer = null;
    }
    const p = warmProc;
    warmProc = null;
    if (p && !p.dead) {
      try {
        p.child.kill();
      } catch {}
    }
  }

  process.once('exit', shutdown);

  return {
    warmUp,
    runWarmTurn,
    runOneOff,
    setModel,
    getModel,
    getStatus,
    resetSession,
    shutdown,
  };
}
