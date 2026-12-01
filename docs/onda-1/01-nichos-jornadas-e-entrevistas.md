# Nichos, jornadas e entrevistas

**Esta página é um instrumento de referência, não um gate de construção.** As jornadas abaixo são hipóteses operacionais derivadas da análise de mercado e dos fluxos definidos no produto. Devem ser confrontadas com testes representativos, telemetria e observação assistida na homologação/pilotos. Entrevistas são complementares e só devem ser usadas para responder lacunas específicas.

## Perfis operacionais de referência (não exclusivos)
| | Pet shop | Assistência técnica / manutenção |
|---|---|---|
| Porte | 1 a 2 unidades, 2 a 15 pessoas | 1 a 2 unidades, 2 a 20 pessoas |
| Quem compra | dono ou gerente | dono ou responsável pela operação |
| Dor suposta | agenda por telefone e mensagem, faltas, estoque sem controle | orçamento sem retorno, status perguntado a toda hora, peça esquecida |
| Condições específicas | fluxos veterinários/saúde que envolvam dados sensíveis exigem controles LGPD, autorização e homologação próprios; não são excluídos da arquitetura horizontal | trabalhos regulados exigem validação de requisitos e permissões específicos |

## Jornada: assistência (valida §32.1)
Solicitação → triagem → agendamento da visita ou recebimento → orçamento → aprovação → ordem de serviço → consumo de peça → conclusão → recebimento → pós-venda.

Exceções a confirmar: recusa ou silêncio no orçamento; orçamento complementar; falta de peça; cliente ausente; garantia e retorno; aparelho não retirado; pagamento parcial; sinal e devolução.

## Jornada: pet shop (valida a cadeia de §33.4)
Cadastro do tutor e do animal → reserva de banho/tosa → confirmação → execução → venda de produto → baixa de estoque → recebimento → reposição → retorno programado.

Exceções a confirmar: atraso e falta; animal que não pode ser atendido; serviço que dura mais; pacote ou assinatura; troca de profissional; produto vencido; venda sem cadastro; compra de fornecedor.

## Cobertura do produto e dependências
Fornecedor e pedido de compra, lote e validade, caixa e venda de balcão, sinal e pacote estão especificados em [04](04-regras-operacionais.md) ou pertencem às ondas de implementação correspondentes. A execução não depende de entrevistas prévias.

## Roteiro de entrevista complementar (30 a 40 minutos)
Usar somente quando telemetria, testes e observação não responderem a uma questão relevante. Peça casos concretos (“como foi a última vez que…”), não opinião sobre o produto.

1. Conte o último atendimento, do primeiro contato ao pagamento. Onde cada informação ficou anotada?
2. Qual foi o último problema que custou dinheiro ou cliente? Com que frequência acontece?
3. Como a agenda é marcada e o que acontece quando alguém falta?
4. Como o orçamento é enviado, aprovado e cobrado?
5. Como você sabe o que há em estoque? Quando faltou algo pela última vez?
6. Quais sistemas e planilhas usa hoje? O que não abriria mão? Que dados precisaria trazer?
7. Quem usa, em que aparelho, com que internet?
8. Quem decide a compra? Quanto paga hoje por ferramentas?
9. O que precisaria acontecer em 30 dias para valer a pena?
10. Toparia testar com dados reais? Quem seria o responsável pelo piloto?

Registre por empresa: nicho, porte, volume semanal, sistemas atuais, três maiores dores, exceções citadas, disposição a pagar informada e se topa pilotar. Não publique nomes nem dados das empresas neste repositório.

## Preço
A hipótese de preço e empacotamento será consolidada nas Ondas 3 e 5 com base em custo real de servir, alternativas competitivas, valor operacional e estrutura privada de monetização. Disposição a pagar será medida nos pilotos; entrevistas não são fonte única nem obrigatória.
