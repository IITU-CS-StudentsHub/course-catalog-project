import "server-only";
import { apiFetch } from "@/lib/api";

export type GraphQLErrorItem = {
  message: string;
  path?: (string | number)[];
  extensions?: { code?: string };
};

export class GraphQLRequestError extends Error {
  errors: GraphQLErrorItem[];
  status: number;

  constructor(errors: GraphQLErrorItem[], status = 200) {
    super(errors.map((e) => e.message).join("; "));
    this.name = "GraphQLRequestError";
    this.errors = errors;
    this.status = status;
  }
}

export async function gql<T>(
  query: string,
  variables?: Record<string, unknown>,
  token?: string,
): Promise<T> {
  const res = await apiFetch("/graphql", { method: "POST", json: { query, variables }, token });
  if (res.status === 401) {
    throw new GraphQLRequestError([{ message: "Not authenticated" }], 401);
  }
  if (!res.ok) {
    throw new Error(`API error: ${res.status}`);
  }
  const body = (await res.json()) as { data: T | null; errors?: GraphQLErrorItem[] };
  if (body.errors?.length) {
    throw new GraphQLRequestError(body.errors);
  }
  return body.data as T;
}
