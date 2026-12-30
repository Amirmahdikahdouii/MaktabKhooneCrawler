/**
 * Note: When using the Node.JS APIs, the config file
 * doesn't apply. Instead, pass options directly to the APIs.
 *
 * All configuration options: https://remotion.dev/docs/config
 */

import { Config } from "@remotion/cli/config";
import { existsSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";

const chrome = join(
  homedir(),
  ".local/share/remotion/chrome-headless-shell/chrome-headless-shell-linux64/chrome-headless-shell",
);
if (existsSync(chrome)) Config.setBrowserExecutable(chrome);

Config.setRspack(true);
Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);
Config.setDefaultPremountInSeconds(2);
