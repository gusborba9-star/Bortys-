# Itens prioritários de ondas futuras que afetam o modelo (D5)

Revisão dos blocos marcados como P0 nas Ondas 4 a 6. Antecipado agora o que seria caro corrigir depois de haver dados.

## Antecipado no modelo
| Origem | Mudança | Motivo |
|---|---|---|
| Blueprint §31.8 e Roadmap §24-F hierarquia | empresa legal entre conta e unidade; cliente pertence a ela ([ADR-0008](adr/ADR-0008-hierarquia-e-limites.md)) | mudar a posse de clientes com dados reais seria caro e arriscado |
| Blueprint e Roadmap §14 direitos de acesso | limites de unidades, acessos e empresas legais, com histórico de uso | impedir que um contrato pequeno atenda uma rede |
| Roadmap §14 e §30.3 ciclo de vida | estados da unidade, retenção de vaga, redução agendada e operações financeiras após o encerramento ([ADR-0009](adr/ADR-0009-ciclo-de-vida-da-unidade.md)) | dados financeiros e vagas não se corrigem depois sem perda |
| §34.1 canais e atribuição | `source_channel` em solicitações e reservas, imutável | origem não se reconstrói depois |
| §30.4 e §31.4 consentimento | canal obrigatório, sem valor “todos” | consentimento antigo sem canal seria ambíguo |
| §30.4 e §31.4 atendimento | tipo de conversa: venda, atendimento, campanha, recuperação | separar filas e regras desde o início |

## Aditivo: entra na própria onda
| Origem | Mudança futura |
|---|---|
| §26.2 células e regiões | célula e região na empresa; identificadores já são globais |
| §26.3, §26.4, §27, §29, §35.4 integrações | registro de conectores, capacidades, checkpoints, agente local, autoridade por campo |
| §28 setor público | hierarquia de unidades. **Atenção:** muda a avaliação de permissão por unidade e exige novos testes de isolamento |
| §30.4, §31.4 | filas, SLA, atribuição e limite de frequência |
| §34.5, §35.7 comercial e marca | direitos de loja, domínio, destaque e atribuição de marca |
| §35.5 Guide | base de conhecimento versionada |

§35.3 (rotas de implantação) usa a importação definida em [04](04-regras-operacionais.md) e não exige mudança agora.
