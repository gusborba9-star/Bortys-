"use client";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <main>
      <h1>Algo deu errado</h1>
      <p>Não foi possível carregar esta página. Nada foi alterado.</p>
      <button type="button" onClick={reset}>
        Tentar de novo
      </button>
    </main>
  );
}
