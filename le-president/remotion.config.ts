import {Config} from '@remotion/cli/config';
Config.setVideoImageFormat('jpeg');
Config.setJpegQuality(92);
Config.setConcurrency(4);
Config.setOverwriteOutput(true);
// Use the pre-installed headless Chromium when available (offline-friendly).
const local = '/opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell';
try {
  // eslint-disable-next-line @typescript-eslint/no-var-requires
  if (require('fs').existsSync(local)) Config.setBrowserExecutable(local);
} catch (e) {}
