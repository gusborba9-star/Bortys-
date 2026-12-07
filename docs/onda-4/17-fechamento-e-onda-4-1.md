# Fechamento da Onda 4 e abertura da Onda 4.1

**Data:** 2026-12-05.

## Conferência (documentos × código × banco)
- Migrações 33, 34 e 35 aplicadas no banco hospedado; as tabelas novas com RLS ligada e sem concessão a anônimos ou ao aplicativo; funções de limpeza e de fila sem execução para o aplicativo; cinco rotinas agendadas ativas (`bortys-outbox`, `bortys-cron-log`, `bortys-adulthood`, `bortys-privacy-alerts`, `bortys-purge`).
- Toda proteção nova passou por sabotagem automática (J1: 4 fatias; J2: 22; J3: 15). Duas sabotagens antigas da exclusão de responsável apontavam para função já substituída e foram reapontadas.
- Suíte completa do banco e testes de navegador verdes no CI antes de cada mescla.

## Comparação com o mercado (sem preços)
Sistemas consolidados de agenda e prontuário (clínicas, estética, pet, assistência) tratam o cliente final como destinatário de lembretes, não como parte do sistema. O Bortys já entrega o que costuma faltar ou vir genérico:
- canal em duas vias que vira tarefa com responsável e prazo, com fila e escalonamento;
- Sentinela do que deixou de acontecer, com regra explicada e adiamento por prazo fixo;
- LGPD operacional: pedidos dos titulares com prazo e alertas, exclusão que retém só o obrigatório e depois apaga, dependentes e curatela, incidente com relógio de 24 h;
- carteira do paciente em várias empresas, com histórico de acessos visível a ele.

Brechas que o mercado cobre e que o Bortys ainda não: lembretes automáticos por WhatsApp/SMS/e-mail, página pública de agendamento, atendimento em campo com rota, anexos tipados e importação com prévia de origem do dado. Todas entram na 4.1 ou na onda de campo.

## Onda 4.1 (extra, registrada)
Depende do dono: domínio, e-mail do encarregado e página pública de suboperadores, verificação do domínio e chave dedicada no provedor de e-mail, SMTP próprio no Supabase antes do lançamento, DPA finalizado pelo advogado, contas reais por convite com MFA, conferir «Allow anonymous sign-ins» desligado e «Confirm email» ligado, decidir se os documentos de auditoria competitiva ficam no repositório público.

Constrói o Claude: trabalhador web que envia a fila de e-mail; lembretes automáticos; acesso do suporte com consentimento; exportação ao fim do contrato; site público; transferência entre profissionais; origem do dado, importação com prévia e anexos tipados; trilha de direitos por empresa; depois, atendimento em campo. (Anexos tipados e atendimento em campo: construídos e testados em 2026-12-07, ver [25](25-anexos-e-atendimento-em-campo.md).)
