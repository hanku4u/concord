// Typed calls over the request service (`10` P5; API-1; `05` P21). Each call names an operation by method and path as
// the generated schema spells it; the compiler then checks the path parameters, the query, the request body, and the
// success type against `schema.d.ts`, so a body the backend would refuse as malformed cannot be written.
import { request } from "./client";
import type { paths } from "./schema";

type Method = "get" | "post" | "put" | "patch" | "delete";
type Path = keyof paths;

/** The methods a path defines: the schema marks the others `never` or `undefined`. */
type MethodOf<P extends Path> = {
  [M in Method]: paths[P][M] extends undefined | never ? never : M;
}[Method];

type Operation<P extends Path, M extends Method> = NonNullable<paths[P][M]>;
type Json<T> = T extends { content: { "application/json": infer B } } ? B : never;

type BodyOf<O> = O extends { requestBody: infer R } ? Json<R>
  : O extends { requestBody?: infer R } ? Json<NonNullable<R>> | undefined
    : undefined;
type PathParamsOf<O> = O extends { parameters: { path: infer P } } ? (P extends undefined ? never : P) : never;
/** `required` when the schema marks the query itself required (some parameter has no default). */
type QueryOf<O> = O extends { parameters: { query: infer Q } } ? { required: Exclude<Q, undefined> }
  : O extends { parameters: { query?: infer Q } } ? ([Exclude<Q, undefined>] extends [never] ? never
    : { optional: Exclude<Q, undefined> })
    : never;
/** A success without a JSON body is `undefined`, never `never`, so its result cannot be used by mistake. */
type JsonOrNothing<T> = [Json<T>] extends [never] ? undefined : Json<T>;
type SuccessOf<O> = O extends { responses: infer R }
  ? R extends { 200: infer A } ? JsonOrNothing<A>
    : R extends { 201: infer A } ? JsonOrNothing<A>
      : undefined
  : never;

type Options<O> =
  & ([PathParamsOf<O>] extends [never] ? { params?: never } : { params: PathParamsOf<O> })
  & ([QueryOf<O>] extends [never] ? { query?: never }
    : QueryOf<O> extends { required: infer Q } ? { query: Q }
      : QueryOf<O> extends { optional: infer Q } ? { query?: Q } : never)
  & ([BodyOf<O>] extends [undefined] ? { body?: never } : { body: BodyOf<O> });

const PREFIX = "/api/v1";

/** Fill `{name}` segments from `params` (encoded) and append the query, dropping absent values. */
function url(path: string, params?: Record<string, unknown>, query?: Record<string, unknown>): string {
  const filled = path.replace(/\{(\w+)\}/g, (_, name: string) => encodeURIComponent(String(params?.[name])));
  const search = new URLSearchParams();
  for (const [name, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null) search.set(name, String(value));
  }
  const relative = filled.startsWith(PREFIX) ? filled.slice(PREFIX.length) : filled;
  return search.size ? `${relative}?${search}` : relative;
}

export function call<P extends Path, M extends MethodOf<P>>(
  method: M,
  path: P,
  ...[options]: {} extends Options<Operation<P, M>> ? [Options<Operation<P, M>>?] : [Options<Operation<P, M>>]
): Promise<SuccessOf<Operation<P, M>>> {
  const { params, query, body } = (options ?? {}) as { params?: Record<string, unknown>;
    query?: Record<string, unknown>; body?: unknown };
  return request(method.toUpperCase(), url(path as string, params, query), body);
}

/** The query an operation takes, for callers that build it separately. */
export type QueryFor<P extends Path, M extends MethodOf<P>> = QueryOf<Operation<P, M>> extends { required: infer Q }
  ? Q : QueryOf<Operation<P, M>> extends { optional: infer Q } ? Q : never;
