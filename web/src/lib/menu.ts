/** O menu da empresa: cada entrada tem o endereço, o nome e a frase do atalho de início. */
import type { Message } from "./i18n/translate";

export type MenuEntry = { key: string; path: string; title: Message; text: Message };

/** As chaves são as mesmas que a função `my_menu` do banco devolve. */
export const MENU: MenuEntry[] = [
  { key: "customers", path: "clientes", title: "Clientes", text: "Cadastro, ficha, importação e carteira." },
  { key: "requests", path: "solicitacoes", title: "Solicitações", text: "O que os clientes pedem e a triagem." },
  { key: "quotes", path: "orcamentos", title: "Orçamentos", text: "Linhas, envio com validade e aprovação." },
  { key: "orders", path: "ordens", title: "Ordens de serviço", text: "Do orçamento aprovado à execução." },
  { key: "schedule", path: "agenda", title: "Agenda", text: "Horários por unidade e recurso, sem conflito." },
  { key: "catalog", path: "catalogo", title: "Catálogo", text: "Serviços e produtos com preço e duração." },
  { key: "stock", path: "estoque", title: "Estoque", text: "Saldo por unidade e movimentos." },
  { key: "finance", path: "financeiro", title: "Financeiro", text: "Lançamentos, estornos e recebimentos." },
  { key: "followups", path: "acompanhamento", title: "Acompanhamento", text: "Tarefas e retornos depois do atendimento." },
  { key: "channel", path: "canal", title: "Canal do cliente", text: "Conversas, fila e prazos com o cliente." },
];

/** Só entra o que o banco liberou, na ordem do menu. */
export const visibleMenu = (allowed: ReadonlySet<string>): MenuEntry[] => MENU.filter((e) => allowed.has(e.key));
