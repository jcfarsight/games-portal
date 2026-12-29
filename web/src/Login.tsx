import { useState } from "react";
import { signIn } from "./aws";

export function Login() {
  const [password, setPassword] = useState("");
  const [trouble, setTrouble] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <main className="login">
      <h1>Free games</h1>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          setBusy(true);
          setTrouble(await signIn(password.trim()));
          setBusy(false);
        }}
      >
        {/* Password managers save the login under this name. */}
        <input type="text" name="username" autoComplete="username" value="games" readOnly hidden />
        <label>
          Password
          <input
            type="password"
            name="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        <button type="submit" disabled={busy}>
          Sign in
        </button>
      </form>
      <p role="alert">{trouble}</p>
    </main>
  );
}
