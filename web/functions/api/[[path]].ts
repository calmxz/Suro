/**
 * Runs at Cloudflare, behind Cloudflare Access. It passes each request of the learner app on to
 * Suro's server, with the token of Access in the header `Cf-Access-Jwt-Assertion`. The server
 * checks that token, so this code decides nothing.
 */
export async function onRequest({
  request,
  env,
}: {
  request: Request;
  env: { SURO_SERVER_URL: string };
}): Promise<Response> {
  const { pathname, search } = new URL(request.url);
  // The path never chooses the host: the server's address stays in front of it.
  const address = new URL(env.SURO_SERVER_URL);
  address.pathname = pathname;
  address.search = search;
  // A redirect goes back to the browser, so the token never follows one to another host.
  return fetch(new Request(address, request), { redirect: 'manual' });
}
