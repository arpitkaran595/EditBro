import fs from 'fs';
import path from 'path';
import os from 'os';
import readline from 'readline';
import { execFile, spawn } from 'child_process';

const rl = readline.createInterface({
  input: process.stdin,
  output: process.stdout,
});

function ask(question, defaultVal = '') {
  const hint = defaultVal ? ` [${defaultVal}]` : '';
  return new Promise((resolve) => {
    rl.question(`${question}${hint}: `, (ans) => {
      resolve((ans || defaultVal).trim());
    });
  });
}

function checkTool(cmd) {
  return new Promise((resolve) => {
    const checker = process.platform === 'win32'
      ? ['powershell.exe', ['-NoProfile', '-NonInteractive', '-Command', `(Get-Command '${cmd}' -ErrorAction SilentlyContinue).Source`]]
      : ['which', [cmd]];

    execFile(checker[0], checker[1], { windowsHide: true, timeout: 8000 }, (_err, stdout) => {
      resolve(Boolean((stdout || '').trim()));
    });
  });
}

function createWindowsStartupShortcut(botDir) {
  const batPath = path.join(botDir, 'start-bot.bat');
  const ps = `
$startup = [Environment]::GetFolderPath('Startup')
$scPath = Join-Path $startup 'My-WhatsApp-Bot.lnk'
$shell = New-Object -ComObject WScript.Shell
$sc = $shell.CreateShortcut($scPath)
$sc.TargetPath = '${batPath.replace(/'/g, "''")}'
$sc.WorkingDirectory = '${botDir.replace(/'/g, "''")}'
$sc.WindowStyle = 7
$sc.Description = 'Auto-start Antigravity WhatsApp Bot'
$sc.Save()
`;
  return new Promise((resolve) => {
    execFile('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command', ps], { windowsHide: true }, (err) => {
      resolve(!err);
    });
  });
}

async function main() {
  console.log('\n================================================');
  console.log('   Antigravity x EditBro WhatsApp Bot Setup');
  console.log('================================================\n');

  console.log('Checking installed tools...');
  const [hasAgy, hasFfmpeg, hasWhisper, hasYtDlp] = await Promise.all([
    checkTool('agy'),
    checkTool('ffmpeg'),
    checkTool('whisper'),
    checkTool('yt-dlp'),
  ]);

  console.log(`  ${hasAgy ? '✅' : '❌'} Antigravity CLI (agy)`);
  console.log(`  ${hasFfmpeg ? '✅' : '⚠️'} FFmpeg (optional: compress/preview/reel/trim/frames/burnsubs)`);
  console.log(`  ${hasWhisper ? '✅' : '⚠️'} Whisper (optional: voice notes & subtitles)`);
  console.log(`  ${hasYtDlp ? '✅' : '⚠️'} yt-dlp (optional: YouTube/Reel downloads)\n`);

  const number = (await ask('1. Your WhatsApp number with country code (e.g. 919876543210)')).replace(/\D/g, '');
  if (!number) {
    console.error('WhatsApp number is required.');
    process.exit(1);
  }

  const groupName = await ask(
    '2. Dedicated solo WhatsApp group name (leave empty for Message Yourself)',
    'Antigravity Boii'
  );

  const defaultVideos = path.join(os.homedir(), 'Videos');
  const videoFolder = await ask('3. Folder where your videos/outputs are saved', defaultVideos);

  const animation = await ask(
    '4. Waiting animation style (pacman / wave / rocket / cinema / minimal)',
    'pacman'
  );

  const botDir = process.cwd();
  const inboxDir = path.join(botDir, 'inbox');

  const envContent = [
    '# Your WhatsApp number with country code (no +, spaces, or dashes)',
    `MY_WHATSAPP_NUMBER=${number}`,
    '',
    '# Dedicated solo WhatsApp group name for the bot (leave empty to use "Message Yourself" chat)',
    `BOT_GROUP_NAME=${groupName}`,
    '',
    '# Folder on your computer where your videos are stored',
    `VIDEO_FOLDER=${videoFolder}`,
    '',
    '# Folder where WhatsApp login session files are saved',
    'AUTH_FOLDER=./auth_info',
    '',
    '# Antigravity CLI settings',
    'AGY_COMMAND=agy',
    'AGY_MODEL=gemini-4-hydrogen-low',
    'AGY_TASK_MODEL=gemini-4-neon-medium',
    'AGY_TASK_FALLBACK_MODELS=gemini-4-hydrogen-high,gemini-4-hydrogen-medium',
    'AGY_DEEP_MODEL=gemini-4-neon-medium',
    'AGY_SKIP_PERMISSIONS=true',
    'TASK_TIMEOUT_MS=1800000',
    '',
    '# Working directory where Antigravity will run your tasks',
    `TASK_WORKDIR=${botDir}`,
    '',
    '# Videos larger than this size (in MB) will be sent as a document instead of inline video',
    'INLINE_VIDEO_MAX_MB=16',
    '',
    '# Local-only bridge port so other Antigravity chats can send files/messages to WhatsApp',
    'BRIDGE_PORT=3847',
    '',
    '# Folder where photos/videos/documents sent FROM your phone are saved',
    `INBOX_FOLDER=${inboxDir}`,
    '',
    '# Whisper model for voice notes & subtitles (tiny, base, small)',
    'WHISPER_MODEL=base',
    '',
    '# Private organized Personal Workspace & optional Google Drive Cloud Folder IDs (via gdrive CLI)',
    `PERSONAL_WORKSPACE=${path.join(os.homedir(), 'Personal-Workspace')}`,
    'GDRIVE_PERSONAL_ROOT_ID=',
    'GDRIVE_PERSONAL_VIDEOS_ID=',
    'GDRIVE_PERSONAL_REFS_ID=',
    'GDRIVE_PERSONAL_NOTES_ID=',
    'GDRIVE_PERSONAL_PROJECTS_ID=',
    '',
    '# Optional: Local Google Drive desktop sync folder path (e.g. G:\\My Drive\\Uploads)',
    'DRIVE_UPLOAD_FOLDER=',
    '',
  ].join('\n');

  fs.writeFileSync(path.join(botDir, '.env'), envContent, 'utf8');
  fs.writeFileSync(
    path.join(botDir, 'bot_settings.json'),
    JSON.stringify({ animation, videoFolder, taskModel: 'gemini-4-neon-medium' }, null, 2),
    'utf8'
  );
  console.log('\n✅ Saved .env and bot_settings.json!');

  if (process.platform === 'win32') {
    const autoStart = await ask('5. Auto-start bot on Windows startup? (y/n)', 'y');
    if (autoStart.toLowerCase().startsWith('y')) {
      const ok = await createWindowsStartupShortcut(botDir);
      console.log(ok ? '✅ Added Windows Startup shortcut!' : '⚠️ Could not create Startup shortcut.');
    }
  }

  const credsExists = fs.existsSync(path.join(botDir, 'auth_info', 'creds.json'));
  rl.close();

  if (!credsExists) {
    console.log('\nLaunching one-time WhatsApp login (QR code)...\n');
    const loginProc = spawn(process.execPath, ['login.js'], { stdio: 'inherit', cwd: botDir });
    loginProc.on('close', (code) => {
      if (code === 0) {
        console.log('\n🎉 All done! Start your bot anytime with: node bot.js (or double-click start-bot.bat)\n');
      }
    });
  } else {
    console.log('\n✅ Already logged in to WhatsApp! Start your bot with: node bot.js\n');
  }
}

main().catch((err) => {
  console.error('Setup failed:', err);
  rl.close();
  process.exit(1);
});
