/** The list of pictures you've hidden. It's kept in AWS, so every device agrees. */

async function readList(answer: Response): Promise<Set<string>> {
  if (!answer.ok) throw new Error(`the hidden list answered ${answer.status}`);
  const { hidden } = (await answer.json()) as { hidden?: unknown };
  if (!Array.isArray(hidden) || !hidden.every((key) => typeof key === "string")) {
    throw new Error("the hidden list couldn't be read");
  }
  return new Set(hidden);
}

export async function getHidden(): Promise<Set<string>> {
  return readList(await fetch("/api/hidden", { cache: "no-store" }));
}

async function hash(text: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

export async function setHidden(key: string, hide: boolean): Promise<Set<string>> {
  const body = JSON.stringify({ key });
  return readList(
    await fetch(hide ? "/api/hide" : "/api/show", {
      method: "POST",
      // CloudFront needs the hash to pass a request with a body on to AWS Lambda.
      headers: { "content-type": "application/json", "x-amz-content-sha256": await hash(body) },
      body,
    }),
  );
}
