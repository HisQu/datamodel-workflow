/** Configured agent variables cannot carry credentials or inject code into the process. */
export function agentEnvironmentNameProblem(name: string): string | undefined {
  if (/^(ANTHROPIC_|GOOGLE_APPLICATION_CREDENTIALS$|SSH_AUTH_|DMW_)/i.test(name)
    || /(^|_)(API_?KEY|KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIALS?|AUTH|AUTHORIZATION|COOKIE|PRIVATE_KEY)(_|$)/i.test(name)) {
    return "secret or credential environment variables are forbidden; use the agent's own login";
  }
  if (/^(NODE_OPTIONS|NODE_PATH|LD_.*|DYLD_.*|PYTHONPATH|PYTHONSTARTUP|BASH_ENV|ENV)$/i.test(name)) {
    return "process injection environment variables are forbidden";
  }
  return undefined;
}
