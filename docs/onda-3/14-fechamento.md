# Fechamento da Onda 3 — Clientes e operação (2026-12-03)

Escopo deste fechamento: a trilha acompanhada em [README](README.md) (clientes, carteira, ficha, acompanhamento e acesso de terceiros), fatias 1 a 13. Não afirma o gate da Onda 3 inteira do [plano de referência](../ROADMAP_ONDAS.md) (fluxos dos dois nichos ponta a ponta, sem dupla reserva nem duplicidade de estoque ou lançamento), que depende de catálogo, agenda, orçamento, ordem de serviço, estoque e financeiro, fora desta trilha.

## O que foi entregue (registro de funcionalidades)
| Tema | Funcionalidade | Fatia |
|---|---|---|
| Carteira | Empresa escolhe carteira compartilhada ou por profissional; guarda automática de quem sai; entrega em lote; indicadores sem conteúdo; supervisão por unidade; rótulo da equipe (profissional, vendedor, cuidador, técnico, atendente) | 1, 3, 4, 7, 8 |
| Cliente | Lista, busca, cadastro, ficha, itens atendidos, consentimento por canal e finalidade com histórico; ficha única (linha do tempo) | 2, 9 |
| Entrada de dados | Importação por planilha com conferência de todas as linhas, sem repetir, completando só campos vazios, desfazível; união de duplicados por vínculo, desfazível | 5, 6, 13 |
| Auditoria | Registro de leitura inalterável (a ficha não abre se não conseguir registrar); auditoria das mudanças sem dado pessoal | 3 |
| Terceiros | Convite de contador em um passo, acesso com prazo que vence sozinho, «Minhas empresas»; compartilhamento pontual da ficha (uma pessoa, seções escolhidas, prazo, revogável, com registro de aberturas) | 10, 11 |
| Continuidade | Modelos de acompanhamento, plano na ficha, fila de trabalho por pessoa, passagem de tarefa, desfecho de lista fechada, indicadores de continuidade | 12 |

O registro de diferenciais para divulgação está em [DIFERENCIAIS](../DIFERENCIAIS.md) (linhas 1 a 26, todas validadas por teste).

## Revisão final contra os concorrentes
- **No nível ou acima:** isolamento e permissões por unidade, carteira como o «dono do registro» do Salesforce e HubSpot, e acima deles na guarda automática, no consentimento nativo por canal, na união reversível, no compartilhamento com prazo e no acompanhamento com carteira.
- **Ainda abaixo ou ausente:** acesso de suporte com consentimento (o «login como» dos grandes; a equipe Bortys só vê agregados); tipos de assento (clínico, administrativo, somente leitura), que é decisão comercial sua; canal do paciente (check-in respondido por ele, lembrete automático); módulo clínico. As duas últimas estão registradas no [Roadmap §15-A](../ROADMAP.md) e dependem do canal do cliente e do parecer jurídico.
- **Oportunidade que ninguém no comparativo entrega:** mostrar ao titular quem consultou os dados dele (a base, o registro de leitura, já existe).

## Pendências que são suas ou do jurídico
- Base legal e política de guarda do prontuário; base legal e aviso ao titular no compartilhamento de ficha com terceiro e no contato pós-atendimento; separação entre comunicação operacional e marketing; retenção.
- Posicionamento sobre prontuário certificado (Lei 13.787/2018, SBIS-CFM NGS2, ICP-Brasil) e módulo clínico com prescrição pelo profissional.
- Preço por tipo de assento; MFA da equipe; provedor de e-mail, firewall e limite de requisições; cadastro público desligado no Supabase; planos pagos só no mercado real; proteção de ramo; revisão independente de segurança e LGPD.
- Apagar o ramo antigo `docs/roadmap-em-ondas`; decidir se COMPETITIVE_AUDIT e MARKET_INTELLIGENCE saem do repositório público; importação .xlsx (hoje só CSV ou colar).

## Números de teste da trilha
Banco: suíte completa verde a cada fatia, com proteção por sabotagem (cada sabotagem do banco precisa ser pega por um teste; nenhuma escapou). App: unitários, navegador completo e sabotagens do app a cada fatia. Os totais da última rodada estão no relatório da fatia 13.

## Próxima onda sugerida
Canal do cliente (check-in, lembrete, relato do paciente) e, depois do parecer jurídico, módulo clínico. Em paralelo, acesso de suporte com consentimento.
