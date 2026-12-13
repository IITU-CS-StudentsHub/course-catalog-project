// Liveness of the web server for the Docker healthcheck (DEP-01). No data, no API call.
export function GET() {
  return Response.json({ status: "ok" }, { headers: { "Cache-Control": "no-store" } });
}
