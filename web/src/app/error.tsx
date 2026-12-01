"use client";

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <main>
      <h1>Algo deu errado</h1>
      <p>Não foi possível carregar esta página. Nada foi alterado.</p>
      {error.digest ? <p className="muted">Código para o suporte: {error.digest}</p> : null}
      <button type="button" onClick={reset}>
        Tentar de novo
      </button>
    </main>
  );
}
