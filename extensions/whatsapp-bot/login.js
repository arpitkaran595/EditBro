import 'dotenv/config';
import makeWASocket, {
  useMultiFileAuthState,
  DisconnectReason,
  fetchLatestBaileysVersion,
  Browsers,
} from '@whiskeysockets/baileys';
import pino from 'pino';
import qrcode from 'qrcode-terminal';
import path from 'path';

const AUTH_FOLDER = path.resolve(process.env.AUTH_FOLDER || './auth_info');
const MY_NUMBER = (process.env.MY_WHATSAPP_NUMBER || '').replace(/\D/g, '');
const USE_PAIRING_CODE = process.argv.includes('--pair');

let pairingCodeRequested = false;

async function startLogin() {
  const { state, saveCreds } = await useMultiFileAuthState(AUTH_FOLDER);
  const { version } = await fetchLatestBaileysVersion();

  console.log('\n========================================');
  console.log('   WhatsApp Bot - One-Time Login');
  console.log('========================================\n');

  if (USE_PAIRING_CODE && !MY_NUMBER) {
    console.error('Error: MY_WHATSAPP_NUMBER is not set in .env.');
    process.exit(1);
  }

  const sock = makeWASocket({
    version,
    auth: state,
    logger: pino({ level: 'silent' }),
    browser: Browsers.ubuntu('Chrome'),
    printQRInTerminal: false,
  });

  sock.ev.on('creds.update', saveCreds);

  if (USE_PAIRING_CODE && !state.creds.registered && !pairingCodeRequested) {
    pairingCodeRequested = true;
    setTimeout(async () => {
      try {
        const code = await sock.requestPairingCode(MY_NUMBER);
        const formatted = code?.match(/.{1,4}/g)?.join('-') || code;
        console.log('Pairing Code:', formatted);
        console.log('\nOn your phone:');
        console.log('  1. Open WhatsApp -> Settings -> Linked Devices');
        console.log('  2. Tap "Link a Device" -> "Link with phone number instead"');
        console.log(`  3. Enter this code: ${formatted}\n`);
      } catch (err) {
        console.error('Failed to request pairing code:', err.message);
      }
    }, 3000);
  }

  sock.ev.on('connection.update', (update) => {
    const { connection, lastDisconnect, qr } = update;

    if (qr && !USE_PAIRING_CODE) {
      console.log('Scan this QR code with WhatsApp on your phone:');
      console.log('(WhatsApp -> Linked Devices -> Link a Device)\n');
      qrcode.generate(qr, { small: true });
      console.log('\nTip: If scanning is hard, press Ctrl+C and run: node login.js --pair\n');
    }

    if (connection === 'open') {
      console.log('\n✅ WhatsApp login successful!');
      console.log(`Session saved to: ${AUTH_FOLDER}`);
      console.log('\nNext step: Start your bot by running:\n  node bot.js\n');
      setTimeout(() => process.exit(0), 1500);
    }

    if (connection === 'close') {
      const statusCode = lastDisconnect?.error?.output?.statusCode;
      if (statusCode === DisconnectReason.restartRequired) {
        console.log('WhatsApp requested a quick reconnect to finish linking...');
        startLogin();
      } else if (statusCode === DisconnectReason.loggedOut) {
        console.error('\n❌ Session was logged out. Delete the auth_info folder and try again.');
        process.exit(1);
      } else {
        console.log(`Connection closed (code ${statusCode || 'unknown'}). Retrying...`);
        setTimeout(startLogin, 2000);
      }
    }
  });
}

startLogin().catch((err) => {
  console.error('Login failed:', err);
  process.exit(1);
});
