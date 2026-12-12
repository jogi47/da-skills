// claude-hooks-bridge: runs the project's Claude Code PreToolUse hooks before each OpenCode tool call,
// in Claude's own hook format, and blocks the call when a hook would have blocked it in Claude.
// The hooks stay in .claude/settings.json; this file holds no rules of its own.
// opencode-parity copies it to <project>/.opencode/claude-hooks-bridge/index.js and lists that folder in
// opencode.json (OpenCode refuses a configured plugin path that is not a folder).
// OpenCode cannot pause for a hook's "ask", so an ask blocks and tells the agent to ask the user in chat.
import { spawnSync } from "node:child_process"
import { existsSync, readFileSync } from "node:fs"
import { dirname, join, resolve } from "node:path"
import { fileURLToPath } from "node:url"

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..")

const TOOLS = {
  bash: "Bash", shell: "Bash", read: "Read", edit: "Edit", write: "Write", patch: "Edit", apply_patch: "Edit",
  multiedit: "MultiEdit", grep: "Grep", glob: "Glob", list: "LS", webfetch: "WebFetch", websearch: "WebSearch",
  task: "Task", todowrite: "TodoWrite",
}

function readJson(path) {
  try {
    return existsSync(path) ? JSON.parse(readFileSync(path, "utf8")) : {}
  } catch {
    return {}
  }
}

function mcpServers(root) {
  return Object.keys(readJson(join(root, ".mcp.json")).mcpServers ?? {})
}

const fold = (name) => name.replace(/[^A-Za-z0-9_]/g, "_")

// OpenCode tool name and input -> Claude's tool_name and tool_input; null when Claude has no such tool.
export function claudeEvent(tool, input = {}, root = ROOT) {
  const name = String(tool || "")
  const known = TOOLS[name.toLowerCase()]
  const file = input.filePath ?? input.file_path ?? input.path
  if (known === "Bash") return { tool_name: known, tool_input: { command: input.command, description: input.description } }
  if (known === "Read") return { tool_name: known, tool_input: { file_path: file } }
  if (known === "Edit" || known === "MultiEdit")
    return { tool_name: known, tool_input: { file_path: file, old_string: input.oldString, new_string: input.newString } }
  if (known === "Write") return { tool_name: known, tool_input: { file_path: file, content: input.content } }
  if (known === "Grep") return { tool_name: known, tool_input: { pattern: input.pattern, path: input.path, glob: input.include ?? input.glob } }
  if (known) return { tool_name: known, tool_input: input }
  // Longest name first: mongodb_dev_write_find also starts with mongodb_dev_.
  for (const server of mcpServers(root).sort((a, b) => b.length - a.length)) {
    const prefix = `${fold(server)}_`
    if (name.startsWith(prefix)) return { tool_name: `mcp__${server}__${name.slice(prefix.length)}`, tool_input: input }
  }
  return null
}

// Claude's matcher rule: empty or "*" matches every tool, plain names joined by | match exactly,
// anything else is a regular expression over the whole tool name.
export function matches(matcher, toolName) {
  if (!matcher || matcher === "*") return true
  if (/^[A-Za-z0-9_|]+$/.test(matcher)) return matcher.split("|").includes(toolName)
  try {
    return new RegExp(`^(?:${matcher})$`).test(toolName)
  } catch {
    return false
  }
}

export function preToolHooks(root = ROOT) {
  const hooks = []
  for (const file of ["settings.json", "settings.local.json"]) {
    for (const group of readJson(join(root, ".claude", file)).hooks?.PreToolUse ?? []) {
      for (const hook of group.hooks ?? []) {
        if (hook.type === "command" && hook.command) hooks.push({ matcher: group.matcher, hook })
      }
    }
  }
  return hooks
}

// What one hook run means: { block: reason } or null to let the call through.
export function verdict(result, hook) {
  if (result.error || result.status === null) {
    return hook.onFailure === "block" ? { block: `Claude hook could not run: ${hook.command}` } : null
  }
  if (result.status === 2) return { block: (result.stderr || "").trim() || "Blocked by a Claude hook" }
  if (result.status !== 0) return null
  const text = (result.stdout || "").trim()
  if (!text.startsWith("{")) return null
  let output
  try {
    output = JSON.parse(text)
  } catch {
    return null
  }
  if (output.continue === false) return { block: output.stopReason || "Stopped by a Claude hook" }
  const specific = output.hookSpecificOutput ?? {}
  const decision = specific.permissionDecision ?? (output.decision === "block" ? "deny" : undefined)
  const reason = specific.permissionDecisionReason ?? output.reason ?? ""
  if (decision === "deny") return { block: reason || "Denied by a Claude hook" }
  if (decision === "ask")
    return { block: `In Claude this needs the user's approval first: ${reason} Ask the user in chat; do not retry it another way.` }
  return null
}

export function check(tool, input, root = ROOT) {
  const event = claudeEvent(tool, input, root)
  if (!event) return null
  const payload = JSON.stringify({
    session_id: "opencode", transcript_path: "", cwd: process.cwd(), hook_event_name: "PreToolUse", ...event,
  })
  for (const { matcher, hook } of preToolHooks(root)) {
    if (!matches(matcher, event.tool_name)) continue
    const result = spawnSync("/bin/sh", ["-c", hook.command], {
      input: payload, encoding: "utf8", cwd: root, timeout: (hook.timeout ?? 60) * 1000,
      env: { ...process.env, CLAUDE_PROJECT_DIR: root },
    })
    const outcome = verdict(result, hook)
    if (outcome) return outcome.block
  }
  return null
}

export default {
  id: "claude-hooks-bridge",
  async setup(ctx) {
    await ctx.tool.hook("execute.before", (event) => {
      const reason = check(event?.tool, event?.input)
      if (reason) throw new Error(reason)
    })
  },
}

// node index.js <project root> <opencode tool> '<input json>' prints the decision without OpenCode.
if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url) && process.argv.length >= 4) {
  const [root, tool, input] = process.argv.slice(2)
  const reason = check(tool, JSON.parse(input || "{}"), resolve(root))
  console.log(reason ? `BLOCK ${reason}` : "ALLOW")
}
