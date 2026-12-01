import { confirmCode } from "./actions";

export function CodeForm({ factor }: { factor: string }) {
  return (
    <form action={confirmCode} className="stack">
      <input type="hidden" name="factor" value={factor} />
      <label>
        Código de 6 dígitos
        <input name="code" inputMode="numeric" autoComplete="one-time-code" maxLength={16} required />
      </label>
      <button type="submit">Confirmar código</button>
    </form>
  );
}
