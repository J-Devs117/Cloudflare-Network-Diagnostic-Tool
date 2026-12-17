#!/usr/bin/env node

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { isDeepStrictEqual } from 'node:util';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const VERSION = '1.0.2';
const PROJECT_NAME = 'Cloudflare Network Diagnostic Tool';
// The server runs on Node.js 18 or newer, so every command checks this floor first.
const NODE_FLOOR = 18;
const FLOOR_MESSAGE = 'Node.js 18 or newer is required.';
if (Number(process.versions.node.split('.')[0]) < NODE_FLOOR) {
  console.error(FLOOR_MESSAGE);
  process.exit(1);
}

// The PowerShell installers write under %APPDATA%\Cloudflare-MCP on Windows, and
// `status` reads this path, so a CLI run there must look in the same folder.
function defaultInstallDir() {
  if (process.platform === 'win32') {
    if (!process.env.APPDATA) throw new Error('APPDATA is not set, so the install folder is unknown');
    return path.join(process.env.APPDATA, 'Cloudflare-MCP');
  }
  const homeDir = process.env.HOME || os.homedir();
  if (!homeDir) throw new Error('Unable to determine the user home directory');
  return path.join(homeDir, '.local', 'cloudflare-mcp');
}

class MCPServerCLI {
  constructor() {
    this.installDir = defaultInstallDir();
    this.serverDir = path.join(this.installDir, 'server');
    this.configDir = path.join(this.installDir, 'config');
    this.logFile = path.join(this.installDir, 'install.log');
    this.out = console.log;
  }

  log(message, level = 'INFO') {
    const timestamp = new Date().toISOString().slice(0, 19).replace('T', ' ');
    const msg = `[${timestamp}] [${level}] ${message}`;
    this.out(msg);
    fs.mkdirSync(this.installDir, { recursive: true });
    fs.appendFileSync(this.logFile, `${msg}\n`, 'utf8');
  }

  error(message) {
    this.log(message, 'ERROR');
    process.exitCode = 1;
  }

  warning(message) {
    this.log(message, 'WARN');
  }

  install() {
    const sourceFile = path.resolve(__dirname, '../server/index.js');
    if (!fs.existsSync(sourceFile)) {
      this.error(`Server source not found: ${sourceFile}`);
      return false;
    }

    try {
      fs.mkdirSync(this.serverDir, { recursive: true });
      fs.mkdirSync(this.configDir, { recursive: true });
      const installedServer = path.join(this.serverDir, 'index.js');
      fs.copyFileSync(sourceFile, installedServer);
      fs.writeFileSync(
        path.join(this.serverDir, 'package.json'),
        `${JSON.stringify({ type: 'module' }, null, 2)}\n`,
        'utf8',
      );
      // Both config files are written from this one entry, so they cannot name
      // different servers after a second install overwrites them.
      const entry = { command: process.execPath, args: [installedServer] };
      const config = {
        name: 'Cloudflare Network Diagnostic Tool',
        version: VERSION,
        description: 'Node.js MCP server for Cloudflare network diagnostics',
        type: 'stdio',
        ...entry,
      };
      fs.writeFileSync(path.join(this.configDir, 'mcp-server.json'), `${JSON.stringify(config, null, 2)}\n`, 'utf8');
      const clientConfig = {
        name: 'Cloudflare Diagnostic Client',
        version: VERSION,
        description: 'MCP Client configuration for Cloudflare Network Diagnostic Tool',
        servers: { 'cloudflare-diagnostics': { ...entry } },
      };
      fs.writeFileSync(path.join(this.configDir, 'mcp-client.json'), `${JSON.stringify(clientConfig, null, 2)}\n`, 'utf8');
      this.log(`Installed Node.js MCP server to ${installedServer}`);
      return true;
    } catch (error) {
      this.error(`Installation failed: ${error.message}`);
      return false;
    }
  }

  showVersion() {
    console.log(`${PROJECT_NAME} v${VERSION}`);
  }

  showHelp() {
    console.log(`${PROJECT_NAME} - Node.js CLI

Usage: cloudflare-mcp [command]

Commands:
  install       Install the Node.js MCP server
  start         Start the installed MCP server
  status        Check installation status
  --version     Show version
  --help        Show this help message`);
  }

  readConfigEntry(file) {
    const data = JSON.parse(fs.readFileSync(file, 'utf8'));
    const entry = data.servers ? data.servers['cloudflare-diagnostics'] : data;
    if (
      !entry ||
      typeof entry.command !== 'string' ||
      !Array.isArray(entry.args) ||
      !entry.args.every((arg) => typeof arg === 'string')
    ) {
      throw new Error(`${path.basename(file)} has no server entry`);
    }
    const env = entry.env;
    if (
      env !== undefined &&
      (env === null ||
        typeof env !== 'object' ||
        Array.isArray(env) ||
        !Object.values(env).every((value) => typeof value === 'string'))
    ) {
      throw new Error(`${path.basename(file)} has an invalid env entry`);
    }
    return env === undefined
      ? { command: entry.command, args: entry.args }
      : { command: entry.command, args: entry.args, env };
  }

  readInstallation() {
    const serverConfig = path.join(this.configDir, 'mcp-server.json');
    const clientConfig = path.join(this.configDir, 'mcp-client.json');
    const missing = [serverConfig, clientConfig].filter((file) => !fs.existsSync(file));
    if (missing.length > 0) {
      return { error: `Installation appears incomplete; run \`cloudflare-mcp install\` (missing ${missing.join(', ')})` };
    }

    let server;
    let client;
    try {
      server = this.readConfigEntry(serverConfig);
      client = this.readConfigEntry(clientConfig);
    } catch (error) {
      return { error: `Cannot read the config files: ${error.message}` };
    }
    if (!isDeepStrictEqual(server, client)) {
      return { error: 'The two config files name different servers; run `cloudflare-mcp install` again' };
    }

    const samePath = (left, right) => {
      const a = path.normalize(left);
      const b = path.normalize(right);
      return process.platform === 'win32' ? a.toLowerCase() === b.toLowerCase() : a === b;
    };
    const isFile = (candidate) => {
      try {
        return fs.statSync(candidate).isFile();
      } catch {
        return false;
      }
    };
    const isExecutable = (candidate) => {
      if (!path.isAbsolute(candidate) || !isFile(candidate)) return false;
      if (process.platform === 'win32') {
        // spawn() without a shell can only run .exe and .com directly; a .cmd or .bat
        // file, or a plain text file, must fail here and not at spawn time.
        return ['.exe', '.com'].includes(path.extname(candidate).toLowerCase());
      }
      try {
        fs.accessSync(candidate, fs.constants.X_OK);
        return true;
      } catch {
        return false;
      }
    };
    // Status and start read the same entry. The CLI writes the flat Node server, while
    // the unified installers write server/node/index.js or server/python/index.py, and
    // the Python installers write server/index.py or server/python/index.py. Any
    // absolute executable recorded in the configs can launch a selected file; status
    // must not require the Node process running it, and a directory or a file Windows
    // cannot run is not launchable.
    const installedServers = [
      path.join(this.serverDir, 'index.js'),
      path.join(this.serverDir, 'node', 'index.js'),
      path.join(this.serverDir, 'index.py'),
      path.join(this.serverDir, 'python', 'index.py'),
    ];
    const selectsServer = (entry) => {
      if (entry.args.length !== 1) return false;
      const installedFile = entry.args[0];
      if (!installedServers.some((candidate) => samePath(installedFile, candidate))) return false;
      if (!isFile(installedFile)) return false;
      return isExecutable(entry.command);
    };
    for (const [file, entry] of [[serverConfig, server], [clientConfig, client]]) {
      if (!selectsServer(entry)) {
        return { error: `${path.basename(file)} does not select an installed server; run \`cloudflare-mcp install\` again` };
      }
    }
    return { entry: server };
  }

  checkInstallation() {
    const installation = this.readInstallation();
    if (installation.error) {
      this.warning(installation.error);
      return false;
    }
    this.log(`Install folder: ${this.installDir}`);
    this.log('Installation is complete');
    return true;
  }

  startServer() {
    // The child inherits stdout and speaks JSON-RPC on it, so every line this process
    // prints from here on would reach the MCP client as a malformed message.
    this.out = console.error;
    const installation = this.readInstallation();
    if (installation.error) {
      this.error(installation.error);
      return;
    }

    const { command, args, env } = installation.entry;
    this.log('Starting MCP server (stdio)...');
    const child = spawn(command, args, {
      stdio: 'inherit',
      env: env ? { ...process.env, ...env } : process.env,
    });
    child.once('error', (error) => {
      this.error(`Unable to start MCP server: ${error.message}`);
    });
    child.once('exit', (code, signal) => {
      if (signal) {
        this.log(`MCP server stopped by signal ${signal}`);
      } else if (code !== 0) {
        this.error(`MCP server exited with code ${code}`);
      }
    });
  }
}

let cli;
try {
  cli = new MCPServerCLI();
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}

if (cli) {
  const command = process.argv[2];
  switch (command) {
    case 'install':
      cli.install();
      break;
    case 'start':
      cli.startServer();
      break;
    case 'status':
      if (!cli.checkInstallation()) process.exitCode = 1;
      break;
    case '--version':
    case '-v':
      cli.showVersion();
      break;
    case '--help':
    case '-h':
    case undefined:
      cli.showHelp();
      break;
    default:
      console.error(`Unknown command: ${command}`);
      cli.showHelp();
      process.exitCode = 1;
  }
}
