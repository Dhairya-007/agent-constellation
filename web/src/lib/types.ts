export type Tokens = { input: number; cache_read: number; cache_write: number; output: number; total: number };

export type Agent = {
  id: string;
  type: string;
  slot: number;
  description: string;
  model: string;
  depth: number;
  parent: string;
  background: boolean;
  finished: boolean | null;
  start: number;
  end: number;
  dispatched: number | null;
  returned: number | null;
  brief: string;
  result: string;
  brief_chars: number;
  result_chars: number;
  tools: Record<string, number>;
  writes: string[];
  write_count: number;
  read_count: number;
  command_count: number;
  tokens: Tokens;
  errors: number;
  turns: number;
  lane: number;
  writer: boolean;
  reviewer: boolean;
};

export type Status = "pass" | "warn" | "fail" | "skip";

export type Check = { key: string; title: string; why: string; status: Status; summary: string; evidence: string[] };

export type Report = { score: number | null; grade: string; checks: Check[]; peak: number };

export type SessionData = {
  generator: { name: string; version: string; generated: number; redacted: boolean };
  session: {
    id: string;
    project: string;
    title: string;
    start: number;
    end: number;
    duration: number;
    tokens: Tokens;
    tools: Record<string, number>;
    agent_count: number;
    total_tokens: number;
    models: Record<string, number>;
  };
  agents: Agent[];
  report: Report;
  mtime?: number;
  live?: boolean;
  demo?: boolean;
};

export type SessionSummary = {
  id: string;
  project: string;
  title: string;
  start: number;
  end: number;
  mtime: number;
  agents: number;
  tokens: number;
  grade: string;
  score: number | null;
  peak: number;
  live: boolean;
  demo: boolean;
};
