# 4.1 — Anexos tipados e atendimento em campo (T-11 + T-12)

Trilha do canal do cliente (rótulo histórico «Onda 4.1»; ver [painel, seção 3](../PAINEL_DE_PROGRESSO.md)). Estado: **implementada e testada** (estado 4) no banco e no app; sem homologação. Duas tarefas num só ciclo porque compartilham a mesma infraestrutura: a visita em campo é o primeiro assunto «de verdade» que recebe anexos, e o anexo é a prova da visita.

## O que o mercado entrega e o que o Bortys entrega
- **Mercado:** anexo é um arquivo solto na ficha, com tipo e tamanho conferidos só na tela, link público ou que não expira, sem varredura antes de abrir e sem rastro de quem abriu. Visita externa é um compromisso de agenda com «check-in» por GPS gravado com precisão total e sem consentimento específico.
- **Bortys:** o anexo é **tipado e conferido no banco** (tipo de lista fechada, formato e tamanho por tipo, impressão digital SHA-256, nome sem barra nem caractere de controle), **nunca abre antes da varredura**, só é alcançado por função que audita cada abertura e **nunca devolve a chave do arquivo na lista**. A visita em campo tem agenda, resposta do cliente, chegada, desfecho, orientação com confirmação do cliente e **pendência de retorno com prazo**; localização só com declaração de consentimento, arredondada a cerca de 100 m; visita encerrada não muda mais.

## Infraestrutura genérica de anexos (T-11)
- `attachment_kinds` (catálogo): `document`, `photo`, `clinical_report`, `visit_evidence`, `invoice`, cada um com formatos aceitos, tamanho máximo e **retenção por tipo** (laudo: 20 anos; demais: 5). Servem a clínica, serviço, comércio e pet; um tipo novo entra por migration.
- `attachments`: metadados apenas (cliente, assunto, tipo, nome, formato, tamanho, SHA-256, chave de armazenamento, estado, validade da retenção). Nome, tipo, tamanho, impressão digital e chave **nunca mudam**; o estado só anda por `pending → clean | blocked → removed`; `removed` não volta. Ninguém lê nem escreve a tabela: todo acesso é por função.
- Assunto do anexo: o próprio cliente, um agendamento ou uma visita em campo; o assunto precisa existir, ser do mesmo cliente e da mesma empresa (`app.attachment_subject_ok`, ampliada pela T-12).
- Funções: `register_attachment` (permissão de escrita em clientes, visibilidade da ficha, limite de 200 anexos abertos por cliente), `customer_attachments` (sem chave nem impressão digital), `open_attachment` (**só anexo verificado**, só quem enxerga o cliente, sempre auditada), `remove_attachment` (motivo de 3 a 300 caracteres, auditada; o nome some).
- Trabalhador: `worker_attachment_scan` (resultado da varredura, uma única vez por anexo), `worker_attachment_purge_queue` (marca como removido o que venceu a retenção e lista o que o armazenamento ainda precisa apagar), `worker_attachment_purged` (baixa; vale também para titular já apagado). Executáveis só pelo papel do trabalhador.
- LGPD: ao apagar o titular o gatilho retira todos os arquivos de circulação e esconde os nomes; a limpeza física (`purge_customer`) apaga os registros já baixados do armazenamento; a cópia da empresa leva os metadados **sem a chave** de armazenamento; retirar o direito `crm.attachments` (T-10, padrão ligado) só impede anexo novo: ver, abrir e remover seguem.

## Atendimento em campo (T-12)
- Recurso `scheduling.field_visits` (T-10), **desligado por padrão**: a Bortys liga por empresa; sem ele a empresa não agenda visita (`0A000`), mas lê e exporta o que já existe.
- `field_visits`: cliente, agendamento opcional, profissional escalado, data, referência de endereço (≤ 300), resposta do cliente, chegada e saída com localização opcional, desfecho (`done`, `absent`, `refused`, `address_not_found`, `rescheduled`), observação, orientação, confirmação da orientação, pendência de retorno e cancelamento com motivo.
- Regras: só o **profissional escalado** registra chegada e encerra; chegada só na janela de 12 h em torno da data; atendimento realizado exige chegada; orientação só no atendimento realizado; qualquer outro desfecho abre **pendência de retorno em 2 dias**, resolvida por quem atendeu ou por quem tem a guarda (`customers.custody`); localização só em par, com `consent = true` e arredondada (3 casas), sempre ligada à chegada ou à saída; prova de presença e visita encerrada **não mudam por nenhum caminho**; no máximo 20 visitas abertas por cliente; segue a carteira do cliente (quem não vê a ficha não vê a visita).
- Cliente (canal, por e-mail e vínculo): `my_field_visits`, `answer_field_visit` (presente ou ausente, só antes da hora), `confirm_field_visit_guidance`. A orientação só aparece depois do encerramento.
- Lista e pendências nunca devolvem coordenadas; mostram apenas que houve localização. A cópia da empresa leva as visitas. Ao apagar o titular o texto livre (endereço, observação, orientação, retorno) some e a limpeza física apaga as visitas.

## Telas
- **Ficha do cliente:** seção «Anexos» (lista, estado, remoção com motivo) e «Visitas em campo» (agenda, chegada, encerramento, cancelamento, retorno); a seção só aparece com o recurso ligado ou visita existente.
- **Pendências:** `/empresas/[conta]/campo` (fila de retorno com atraso destacado).
- **Canal do cliente:** seção «Visitas» (responder, ler e confirmar a orientação). Tradução em inglês.

## Banco e arquivos
Migrations `20261207100000_attachments.sql` e `20261207110000_field_visits.sql`; registro de esquemas (versão 8: entidades `attachment_kind`, `attachment`, `field_visit`, cinco relações, três consumidores ampliados/novos); lista de exposição de RPC (`open_attachment` e `register_attachment`, sem consumidor web até o armazenamento); `db/down.sql`; stub do e2e.

## Evidências
- Banco: `tests/test_attachments.py` (16 testes) e `tests/test_field_visits.py` (21 testes), incluindo cenários adversariais (outra empresa e outra carteira, chave nunca exposta, abrir sem varredura, estado e identidade imutáveis, funções do trabalhador fechadas, retenção e fila, apagamento do titular e limpeza física, janela de chegada, localização sem consentimento, visita de outro cliente pelo canal).
- App: `web/tests/field.test.ts` (leitura dos formulários e rótulos), e2e `web/e2e/test_z_field.py` (visita completa com a resposta e a confirmação do cliente; visita perdida e pendência de retorno).
- Sabotagens: ver painel (YM36 e YM37).

## Limites
- **O envio do arquivo (bytes) não está construído:** depende de um bucket privado e de um serviço de varredura (dependência externa, registrada no painel). Hoje o banco registra o anexo, a ficha lista e remove, e o trabalhador tem as três funções prontas; a tela de envio e o link temporário de abertura entram quando o armazenamento existir.
- A tela não captura coordenadas (o banco e as funções já aceitam, com consentimento); a captura entra com a decisão sobre o aplicativo do profissional.
- Rota e otimização de trajeto, assinatura do cliente e foto da visita ficam para uma etapa seguinte.
- Sem homologação por quem opera.
