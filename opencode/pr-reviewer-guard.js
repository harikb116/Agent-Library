// OpenCode 2 plugin: runs guard.py of the pr-review skill before each tool call of the pr-reviewer agent.
//
// The agent's file denies every shell command, and a hook cannot lift a deny. So when the guard passes the first command, this plugin turns that rule
// into "ask", and from then on answers each question itself: yes for a command that the guard has just passed, no for anything else. If the plugin or
// the guard is missing or broken, the deny stays and the agent has no shell. Other agents are not affected.
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

const AGENT = "pr-reviewer";
const GUARD = fileURLToPath(new URL("../skills/pr-review/scripts/guard.py", import.meta.url));
const ASK = { action: "shell", resource: "*", effect: "ask" };
const AS_CLAUDE = {
  shell: (input) => ["Bash", { command: input.command }],
  read: (input) => ["Read", { file_path: input.path }],
  glob: (input) => ["Glob", { pattern: input.pattern, path: input.path }],
  grep: (input) => ["Grep", { pattern: input.pattern, path: input.path, glob: input.include }],
};

function check(tool, input, project) {
  if (tool === "skill" && input?.id === "pr-review") return;
  const convert = Object.hasOwn(AS_CLAUDE, tool) && AS_CLAUDE[tool];
  if (!convert) throw new Error(`pr-reviewer guard: the ${tool} tool is not for reviewing.`);
  if (input.workdir && resolve(project, input.workdir) !== resolve(project)) {
    throw new Error("pr-reviewer guard: run commands in the project folder, without workdir.");
  }
  if (!existsSync(GUARD)) throw new Error("pr-reviewer guard: guard.py is missing, install the pr-review skill.");
  const [tool_name, tool_input] = convert(input);
  const done = spawnSync("python3", [GUARD], {
    input: JSON.stringify({ tool_name, tool_input, cwd: project }),
    env: { ...process.env, CLAUDE_PROJECT_DIR: project },
    encoding: "utf8",
    timeout: 10000,
  });
  if (done.status !== 0) throw new Error(done.stderr?.trim() || "pr-reviewer guard: the call could not be checked.");
}

export default {
  id: "pr-reviewer-guard",
  async setup(ctx) {
    const project = ctx.location.directory;
    const passed = new Map();
    // Not at the start: OpenCode reads the agent files after the plugins, and would not have the agent yet.
    let opened;
    const open = () => (opened ??= ctx.agent.transform((agents) => {
      if (!agents.get(AGENT)) return;
      agents.update(AGENT, (agent) => {
        agent.permissions = [...agent.permissions, ASK];
      });
    }));
    await ctx.tool.hook("execute.before", async (event) => {
      if (event.agent !== AGENT) return;
      check(event.tool, event.input, project);
      if (event.tool !== "shell") return;
      passed.set(`${event.sessionID} ${event.id}`, event.input.command);
      await open();
    });
    await ctx.permission.hook("evaluate", (event) => {
      if (event.agent !== AGENT || event.action !== "shell") return;
      const key = `${event.sessionID} ${event.source?.id}`;
      const command = passed.get(key);
      passed.delete(key);
      event.effect = command !== undefined && event.resources.every((part) => part.trim() === command.trim()) ? "allow" : "deny";
    });
  },
};
