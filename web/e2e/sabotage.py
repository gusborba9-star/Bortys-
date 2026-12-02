#!/usr/bin/env python3
"""Retira uma proteção do app por vez e exige que algum teste reprove.

    python3 web/e2e/sabotage.py                 todas
    python3 web/e2e/sabotage.py "nome" ...      escolhidas

`BORTYS_SHARD=1/2` roda só uma parte; juntas, as partes cobrem todas.

Altera os arquivos no lugar e sempre os devolve como estavam.
"""
import os
import pathlib
import subprocess
import sys

WEB = pathlib.Path(__file__).resolve().parents[1]
ROOT = WEB.parent

# (nome, arquivo, trecho, troca, como conferir: "unit" ou filtro do pytest)
SABOTAGES = [
    ("clientes: cadastro pede a linha de volta", "src/app/empresas/[conta]/clientes/actions.ts",
     "    name: input.name,\n    phone: input.phone,\n    email: input.email,\n  });",
     "    name: input.name,\n    phone: input.phone,\n    email: input.email,\n  }).select(\"id\");", "clinic_mode_registers"),
    ("clientes: ficha de cliente inexistente não dá 404", "src/app/empresas/[conta]/clientes/[cliente]/page.tsx",
     "  if (!found) notFound();", "  if (!found) return <main />;", "hostile_input_and_other"),
    ("clientes: dado inválido some sem aviso", "src/app/empresas/[conta]/clientes/actions.ts",
     "  redirect(`${isUuid(customer) ? page(tenant, customer) : list(tenant)}?aviso=invalido`);", "  redirect(\"/\");",
     "hostile_input_and_other"),
    ("guarda: quem não tem a guarda vê a página", "src/app/empresas/[conta]/clientes/guarda/page.tsx",
     "  if (!found) notFound();", "  if (!found) return <main />;", "test_custody_hands_over"),
    ("ficha: abre mesmo sem registrar a consulta", "src/lib/data/customers.ts",
     '  if (error) throw await readFailed("record_customer_view", error, "Não foi possível registrar a consulta.");', "",
     "record_stays_closed"),
    ("guarda: entrega sem pedir o motivo", "src/lib/customers.ts",
     "  if (!isUuid(tenant) || !isUuid(from) || !isUuid(to) || from === to || !reason) return null;",
     "  if (!isUuid(tenant) || !isUuid(from) || !isUuid(to) || from === to) return null;", "unit"),
    ("guarda: entrega de quem saiu para ele mesmo", "src/lib/customers.ts",
     "|| !isUuid(to) || from === to ||", "|| !isUuid(to) ||", "unit"),
    ("ficha: último responsável ganha botão de retirar", "src/app/empresas/[conta]/clientes/[cliente]/page.tsx",
     "{team.current.length > 1 ? (", "{true ? (", "responsibles_names"),
    ("guarda: quem saiu aparece sem marca", "src/lib/customers.ts",
     "return known?.departed ? `${base} (${left})` : base;", "return base;", "unit"),
    ("nome: texto grande demais passa", "src/lib/customers.ts",
     "const name = text(form.get(\"name\"), 120);", "const name = text(form.get(\"name\"), 100000);", "unit"),
    ("importação: quem não pode importar vê a tela", "src/app/empresas/[conta]/clientes/importar/page.tsx",
     "  if (!history) notFound();", "  if (!history) return <main />;", "who_may_import"),
    ("importação: importa sem conferir as linhas", "src/app/empresas/[conta]/clientes/importar/importer.tsx",
     "disabled={busy !== null || !checked || !entity || toSend.length === 0 || done !== null}", "disabled={busy !== null || !entity || toSend.length === 0 || done !== null}", "checks_every_row"),
    ("importação: linhas repetidas na planilha entram", "src/lib/import.ts",
     "if (keys.some((k) => seen.has(k))) repeated.add(row.line);", "if (false) repeated.add(row.line);", "unit"),
    ("importação: telefone em notação científica passa", "src/lib/import.ts",
     "else if (phone && SCIENTIFIC.test(phone)) problem", "else if (false) problem", "unit"),
    ("importação: e-mail inválido passa", "src/lib/import.ts",
     '(email.length > 254 || !/^[^\s@]+@[^\s@]+$/.test(email))', "false", "unit"),
    ("importação: fórmula da planilha segue no arquivo de saída", "src/lib/import.ts",
     "/^[=+\\-@\\t\\r]/.test(v)", "false", "unit"),
    ("importação: completar não manda quem já existe", "src/app/empresas/[conta]/clientes/importar/importer.tsx",
     'verdicts.get(r.line) === "ja_existe" && (r.phone || r.email)', "false", "complete_empty"),
    ("importação: completar manda quem já existe sem pedir", "src/app/empresas/[conta]/clientes/importar/importer.tsx",
     "const completable = fill ? rows.filter(", "const completable = true ? rows.filter(", "test_import_a_spreadsheet"),
    ("acessos: gestor vê comandos sobre o proprietário", "src/app/empresas/[conta]/acessos/page.tsx",
     "{person.owner && !person.self && !access.viewerOwns ? (", "{false ? (", "manager_is_not_offered"),
    ("início: sem aviso para quem não tem o que abrir", "src/app/page.tsx",
     "{!managed[index] && !modules[index] ? (", "{false ? (", "nothing_to_open"),
    ("porta: envio sem sessão passa pelo proxy", "src/proxy.ts",
     "if (!signedIn && !open) {",
     'if (!signedIn && !open && request.method === "GET") {', "stop_at_the_door"),
    ("superfície: otimizador de imagens ligado", "next.config.ts", "images: { unoptimized: true, localPatterns: [], remotePatterns: [] },", "",
     "image_optimizer"),
    ("superfície: serviço de imagens aceita arquivos do site", "next.config.ts", "localPatterns: [], ", "",
     "unit"),
    ("hospedagem: a main publica sozinha", "vercel.json", '"**": false', '"**": true', "unit"),
    ("registro: o app lê coluna não declarada", "src/lib/data/access.ts",
     'select("id,name,status")', 'select("id,name,status,slug")', "unit"),
    ("porta: sem sessão passa pelo proxy", "src/proxy.ts",
     "if (!signedIn && !open) {", "if (false) {", "closed_by_default"),
    ("porta: caminho aberto a mais", "src/proxy.ts",
     'new Set(["/login"])', 'new Set(["/login", "/qualquer"])', "closed_by_default"),
    ("sessão: página confia só na assinatura do token", "src/lib/auth/session.ts",
     "const { data, error } = await supabase.auth.getUser();\n  const user = data.user;",
     "const { data, error } = await supabase.auth.getClaims();\n  const c = data?.claims;\n"
     "  const user = c ? { id: c.sub, email: c.email, is_anonymous: c.is_anonymous } : null;",
     "removes_the_session_for_good"),
    ("sessão: anônimo passa pelo proxy", "src/proxy.ts",
     "claims?.is_anonymous !== true;", "true;", "anonymous_session"),
    ("sessão: redirecionamento perde os cookies", "src/proxy.ts",
     "for (const cookie of response.cookies.getAll()) redirect.cookies.set(cookie);", "",
     "without_a_valid_renewal"),
    ("sessão: renovação não chega ao navegador", "src/proxy.ts",
     "for (const { name, value, options } of toSet) response.cookies.set(name, value, options);", "",
     "expired_token_is_renewed"),
    ("saída: não encerra a sessão", "src/app/actions.ts",
     'const { error } = await supabase.auth.signOut({ scope: "local" });', "const error = null as null | { status: number };",
     "even_if_the_server_fails or removes_the_session_for_good"),
    ("sessão: anônimo reconhecido pela página", "src/lib/auth/session.ts",
     "if (error || !user || user.is_anonymous) return null;", "if (error || !user) return null;",
     "anonymous_session"),
    ("saída: derruba os outros aparelhos", "src/app/actions.ts",
     'signOut({ scope: "local" })', 'signOut({ scope: "global" })', "keeps_the_other_device"),
    ("cookie: legível por script", "src/lib/auth/cookies.ts", "httpOnly: true,", "httpOnly: false,",
     "out_of_reach"),
    ("cookie: sem Secure", "src/lib/auth/cookies.ts", "secure: production,", "secure: false,", "unit"),
    ("cookie: enviado por outro site", "src/lib/auth/cookies.ts", 'sameSite: "lax",', 'sameSite: "none",',
     "out_of_reach"),
    ("destino: aceita qualquer endereço", "src/lib/security/redirect.ts",
     'if (!value.startsWith("/") || value.startsWith("//")) return "/";',
     'if (value) return value;', "never_sends or hidden_destination"),
    ("destino: aceita //outro-site", "src/lib/security/redirect.ts",
     'url.origin !== BASE || url.pathname.startsWith("//")', "url.origin !== BASE", "unit"),
    ("destino: sem conferência no servidor", "src/app/login/actions.ts",
     'redirect(safeNextPath(form.get("next")));', 'redirect(String(form.get("next")));', "hidden_destination"),
    ("login: conta o motivo da recusa", "src/app/login/actions.ts",
     "return { error: loginError(error.status), email };", "return { error: error.message as never, email };",
     "does_not_say_who_exists"),
    ("login: limite de envio solto", "next.config.ts", 'bodySizeLimit: "32kb"', 'bodySizeLimit: "10mb"',
     "from_another_site"),
    ("login: aceita envio de outro site", "next.config.ts", 'serverActions: { bodySizeLimit: "32kb" },',
     'serverActions: { bodySizeLimit: "32kb", allowedOrigins: ["exemplo.invalid", "null"] },',
     "from_another_site"),
    ("cabeçalhos: scripts sem assinatura", "src/lib/security/headers.ts",
     "'nonce-${nonce}' 'strict-dynamic'", "'unsafe-inline' 'nonce-${nonce}' 'strict-dynamic'", "security_headers"),
    ("cabeçalhos: política não vai na resposta", "src/proxy.ts",
     'response.headers.set("Content-Security-Policy", csp);', "", "security_headers"),
    ("cabeçalhos: nonce fixo", "src/proxy.ts",
     'Buffer.from(crypto.getRandomValues(new Uint8Array(16))).toString("base64")', '"Zml4bw=="',
     "security_headers"),
    ("cabeçalhos: página guardada em cache", "src/proxy.ts",
     'response.headers.set("Cache-Control", "private, no-store");', "", "security_headers"),
    ("cabeçalhos: sem os fixos", "next.config.ts", "headers: STATIC_SECURITY_HEADERS", "headers: STATIC_SECURITY_HEADERS.slice(0, 1)",
     "static_files"),
    ("cabeçalhos: anuncia o framework", "next.config.ts", "poweredByHeader: false,", "poweredByHeader: true,",
     "security_headers"),
    ("configuração: aceita chave secreta", "src/lib/env.ts",
     '!publishableKey.startsWith("sb_publishable_") && jwtRole(publishableKey) !== "anon"', "false",
     "secret_key"),
    ("configuração: aceita http de fora", "src/lib/env.ts", "LOCAL_HOSTS.has(url.hostname)", "true", "unit"),
    ("convite: aberto a envio sem sessão", "src/proxy.ts",
     "(PUBLIC_READ_PATHS.has(pathname) && READ_METHODS.has(request.method))", "PUBLIC_READ_PATHS.has(pathname)",
     "invitation_page_stop_at_the_door"),
    ("login: aceita envio repassado de outro endereço", "src/app/login/actions.ts",
     'if ((await headers()).has("x-action-forwarded")) return { error: LOGIN_REFUSED, email };', "await headers();",
     "through_another_address"),
    ("convite: código fica no endereço", "src/app/convite/invitation.tsx",
     'if (window.location.hash) window.history.replaceState(null, "", window.location.pathname);', "",
     "two_companies"),
    ("convite: código usado fica no navegador", "src/app/convite/invitation.tsx",
     "    forget();\n    token.current", "    token.current", "two_companies"),
    ("convite: código se perde na ida ao login", "src/app/convite/invitation.tsx",
     "if (fromLink) window.sessionStorage.setItem(KEY, fromLink);", "", "two_companies"),
    ("convite: sem trocar de conta", "src/app/convite/actions.ts",
     'const { error } = await supabase.auth.signOut({ scope: "local" });',
     "const error = null as null | { status: number };", "can_be_switched"),
    ("acessos: revogar com um toque só", "src/app/empresas/[conta]/acessos/page.tsx",
     "<details>\n      <summary>{label}</summary>", "<details open>\n      <summary>{label}</summary>", "two_companies"),
    ("acessos: muda o próprio acesso pela tela", "src/app/empresas/[conta]/acessos/page.tsx",
     "if (person.self) return", "if (false) return", "their_own_access"),
    ("acessos: mistura pessoas de outra empresa", "src/lib/data/team.ts",
     '.eq("tenant_id", tenant).neq("status", "revoked")', '.neq("status", "revoked")', "only_its_company"),
    ("acessos: quem não administra vê a lista", "src/lib/data/team.ts",
     'if (error?.code === "42501") return null;', 'if (error?.code === "42501") return [];',
     "does_not_manage"),
    ("acessos: aviso aceita qualquer nome", "src/lib/invitations.ts",
     'typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null',
     'typeof code === "string" ? (NOTICES[code] ?? null) : null', "unit"),
    ("acessos: mostra o erro do banco", "src/lib/invitations.ts",
     'INVITE_ERRORS[code ?? ""] ?? "Não foi possível criar o convite. Tente de novo.";',
     'INVITE_ERRORS[code ?? ""] ?? `Erro ${code}`;', "unit"),
    ("papéis: criar sobrescreve outro papel", "src/app/empresas/[conta]/acessos/papeis/actions.ts",
     'edited?.key ?? `r_${randomUUID().replaceAll("-", "")}`', 'edited?.key ?? `r_${randomUUID().slice(0, 0)}`',
     "create_invite_change"),
    ("papéis: aceita nome repetido", "src/app/empresas/[conta]/acessos/papeis/actions.ts",
     "role.id !== request.role && sameName", "role.id === request.role && sameName", "creating_never_overwrites"),
    ("papéis: aceita caractere invisível no nome", "src/lib/roles.ts",
     "if (HIDDEN.test(raw)) return null;", "", "unit"),
    ("papéis: nomes comparados letra a letra", "src/lib/roles.ts",
     "fold(a) === fold(b)", "a === b", "unit"),
    ("papéis: proprietário editável na tela", "src/app/empresas/[conta]/acessos/papeis/page.tsx",
     "{role.owner ? (", "{role.name === \"\" ? (", "owner_role_cannot"),
    ("papéis: salvar lê só a primeira parte das permissões", "src/lib/data/team.ts",
     "if (grants.data.length < PAGE) break;", "break;", "list_is_long"),
    ("papéis: quem não administra vê a tela", "src/lib/data/team.ts",
     "if ((await directory(tenant)) === null) return null;", "await directory(tenant);", "sees_no_roles"),
    ("papéis: mistura papéis de outra empresa", "src/lib/data/team.ts",
     'select("id,name,is_owner").eq("tenant_id", tenant).order("name").limit(LIMIT),\n  ]);\n  if (permissions.error',
     'select("id,name,is_owner").order("name").limit(LIMIT),\n  ]);\n  if (permissions.error', "never_show_in_the_other"),
    ("papéis: muda o próprio papel pela tela", "src/app/empresas/[conta]/acessos/page.tsx",
     'person.self || person.status === "invited" ? null', 'person.status === "invited" ? null', "their_own_access"),
    ("papéis: troca papel de convite pendente", "src/app/empresas/[conta]/acessos/page.tsx",
     'person.self || person.status === "invited" ? null', "person.self ? null", "create_invite_change"),
    ("papéis: mostra o erro do banco", "src/lib/roles.ts",
     'NOTICE_BY_ERROR[code ?? ""] ?? "falha"', 'NOTICE_BY_ERROR[code ?? ""] ?? code!', "unit"),
    ("fator: tela aberta a quem não é da equipe", "src/app/seguranca/page.tsx",
     "if ((await platformRole()) === null) notFound();", "await platformRole();", "only_for_the_bortys_team"),
    ("fator: ativar aberto a quem não é da equipe", "src/app/seguranca/actions.ts",
     "if ((await platformRole()) === null) notFound();\n  const factor", "const factor", "replayed_second_factor"),
    ("fator: confirma envio repassado", "src/app/seguranca/actions.ts",
     'if ((await headers()).has("x-action-forwarded")) redirect("/seguranca?aviso=codigo");', "await headers();",
     "replayed_second_factor"),
    ("fator: acrescenta fator a quem já tem", "src/app/seguranca/actions.ts",
     'if (factor.active) redirect("/seguranca");', "", "cannot_add_a_factor"),
    ("fator: cadastro largado continua valendo", "src/app/seguranca/actions.ts",
     "for (const factorId of factor.unfinished) {", "for (const factorId of [] as string[]) {",
     "abandoned_enrollment"),
    ("fator: formulário para fator vindo do endereço", "src/app/seguranca/page.tsx",
     "factor.unfinished.find((id) => id === query.fator)", "(query.fator as string | undefined)",
     "from_the_address"),
    ("fator: link aceita qualquer endereço", "src/lib/mfa.ts",
     'uri.startsWith("otpauth://totp/") ? uri : null', "uri", "unit"),
    ("fator: aceita código malformado", "src/lib/mfa.ts", "/^[0-9]{6}$/", "/[0-9]{6}/", "unit"),
    ("fator: aviso aceita qualquer nome", "src/lib/mfa.ts",
     'typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null',
     'typeof code === "string" ? (NOTICES[code] ?? null) : null', "unit"),
    ("painel: quem não é da equipe passa pela porta", "src/lib/auth/staff.ts",
     "if (role === null) notFound();", "", "leaves_the_team"),
    ("painel: equipe sem segundo fator entra", "src/lib/auth/staff.ts",
     'if (!(await secondFactor()).confirmed) redirect("/seguranca?aviso=exigido");', "", "own_door"),
    ("painel: ação sem porta própria", "src/app/plataforma/act.ts",
     "await requireStaff();", "", "replayed_team_forms"),
    ("painel: ação da equipe aceita envio repassado", "src/app/plataforma/act.ts",
     'if ((await headers()).has("x-action-forwarded")) redirect("/plataforma?aviso=falha");', "await headers();",
     "replayed_team_forms"),
    ("painel: ação segue sem motivo", "src/app/plataforma/act.ts",
     "const reason = readReason(form);\n  if (reason === null) redirect(`${back}motivo`);",
     'const reason = String(form.get("reason") ?? readReason(form));', "missing_reason"),
    ("painel: motivo de qualquer tamanho", "src/lib/modules.ts",
     "return length >= 5 && length <= 2000 ? reason : null;", "return reason;", "unit"),
    ("painel: data passada encerra sem avisar", "src/lib/modules.ts",
     'if (day < today(now) || day > "2100-12-31") return null;', "", "unit"),
    ("painel: dia do direito no fuso errado", "src/lib/modules.ts",
     "T23:59:59-03:00`", "T23:59:59Z`", "unit"),
    ("painel: aviso aceita qualquer nome", "src/lib/modules.ts",
     'typeof code === "string" && Object.hasOwn(table, code) ? table[code]! : null',
     'typeof code === "string" ? (table[code] ?? null) : null', "unit"),
    ("painel: tela antiga muda a etapa", "src/app/plataforma/modulos/actions.ts",
     "p_expected: request.from,\n    }),\n  );\n}\n\nexport async function setRollout",
     "}),\n  );\n}\n\nexport async function setRollout", "stale_screen"),
    ("painel: tela antiga muda a oferta", "src/app/plataforma/modulos/actions.ts",
     "p_rollout: request.rollout,\n      p_reason: reason,\n      p_expected: request.from,",
     "p_rollout: request.rollout,\n      p_reason: reason,", "stale_screen"),
    ("painel: operador vê controles do catálogo", "src/app/plataforma/modulos/page.tsx",
     '{role === "owner" ? <Controls module={module} /> : null}', "<Controls module={module} />",
     "operator_stops"),
    ("painel: suporte vê controles da conta", "src/app/plataforma/empresas/[conta]/page.tsx",
     '{role === "support" ? null : <Controls tenant={account.id} row={row} />}',
     "<Controls tenant={account.id} row={row} />", "operator_stops"),
    ("painel: link da Bortys para todos", "src/app/page.tsx",
     "{staff === null ? null : (", "{false ? null : (", "own_door"),
    ("painel: link de módulos para quem não administra", "src/app/page.tsx",
     "{modules[index] ? (", "{true ? (", "module_manager"),
    ("painel: quem não administra recebe página quebrada", "src/lib/data/modules.ts",
     'if (error?.code === "42501") return null;', "", "module_manager"),
    ("painel: desligar com um toque", "src/app/empresas/[conta]/modulos/page.tsx",
     '<details>\n        <summary>{t("Desligar")}</summary>', '<details open>\n        <summary>{t("Desligar")}</summary>',
     "switches_its_example_module"),
    ("painel: oferece desligar o que outro usa", "src/app/empresas/[conta]/modulos/page.tsx",
     "if (row.required_by.length > 0) {", "if (false) {", "dependencies_are_shown"),
    ("painel: oferece ligar sem a dependência", "src/app/empresas/[conta]/modulos/page.tsx",
     "if (row.waiting_on.length > 0) {", "if (false) {", "dependencies_are_shown"),
    ("registro: o app chama função não declarada", "src/lib/data/team.ts",
     'rpc("invitation_directory"', 'rpc("account_capacity"', "unit"),
    ("fila: página sem a porta da equipe", "src/app/plataforma/fila/page.tsx",
     "const role = await requireStaff();", 'const role = "owner" as string;', "same_door"),
    ("fila: consulta vê o botão de reprocessar", "src/app/plataforma/fila/page.tsx",
     'mayReplay={role !== "support"}', "mayReplay={true}", "support_reads_the_queue"),
    ("fila: continuação ignorada pela tela", "src/app/plataforma/fila/page.tsx",
     "queueEvents(state, readCursor(query.em, query.id))", "queueEvents(state, null)", "pages_from_where"),
    ("fila: evento já resolvido vira pedido inválido", "src/app/plataforma/fila/actions.ts",
     "    replayNoticeFor,\n", "    () => (replayNoticeFor(undefined)),\n", "stale_queue_screen"),
    ("fila: dia impossível chega ao banco", "src/lib/queue.ts",
     'if (Number.isNaN(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== day || day < "2000-01-01") return null;',
     "if (Number.isNaN(parsed.getTime())) return null;", "unit"),
    ("fila: aviso aceita chave herdada", "src/lib/queue.ts",
     'Object.hasOwn(NOTICE_BY_ERROR, code ?? "") ? NOTICE_BY_ERROR[code!]! : "falha";',
     'NOTICE_BY_ERROR[code ?? ""] ?? "falha";', "unit"),
    ("registro: o navegador escolhe o identificador do pedido", "src/proxy.ts",
     "headers.set(CORRELATION_HEADER, requestId);", "", "browser_cannot_choose"),
    ("registro: o banco não recebe o identificador", "src/lib/supabase/server.ts",
     "global: { headers: requestId ? { [CORRELATION_HEADER]: requestId } : {} },", "", "browser_cannot_choose"),
    ("registro: aceita campo fora da forma", "src/lib/log.ts",
     'if (typeof value === "string" && shape.test(value)) line[name] = value;',
     'if (typeof value === "string" && shape) line[name] = value;', "unit"),
    ("registro: recusa do painel sem rastro", "src/app/plataforma/act.ts",
     'if (error) await reportFailure("platform_action", error);', "", "refused_action_is_logged"),
    ("registro: login recusado sem rastro", "src/app/login/actions.ts",
     'await reportFailure("sign_in", error, "auth_error");', "", "refused_login_is_logged"),
    ("registro: erro de página sem rastro", "src/instrumentation.ts",
     "context) => {\n  console.error(", "context) => {\n  String(", "support_code"),

    # ── idioma, tema e papel do dono (etapa 7c) ──
    ("idioma: a página ignora o idioma escolhido", "src/app/layout.tsx",
     "<html lang={locale} ", '<html lang="pt-BR" ', "applies_at_once or follows_the_device"),
    ("tema: a página ignora o tema escolhido", "src/app/layout.tsx",
     'data-theme={theme === "system" ? undefined : theme}', "data-theme={undefined}", "applies_at_once"),
    ("preferências: o login não aplica a escolha guardada", "src/app/login/actions.ts",
     "  await rememberPreferences(await savedPreferences(supabase));\n", "", "another_device"),
    ("preferências: a escolha passa para a pessoa seguinte", "src/app/login/actions.ts",
     "  await rememberPreferences(await savedPreferences(supabase));\n",
     "  const saved = await savedPreferences(supabase);\n  if (saved) await rememberPreferences(saved);\n",
     "next_person"),
    ("preferências: salvar não vale neste aparelho", "src/app/preferencias/actions.ts",
     "  await rememberPreferences(chosen);\n", "", "applies_at_once"),
    ("preferências: falha ao gravar mostra sucesso", "src/app/preferencias/actions.ts",
     '    redirect("/preferencias?aviso=falha");\n', "", "refused_save"),
    ("preferências: falha ao ler impede o login", "src/lib/data/preferences.ts",
     "    return null;\n  }\n  const row", '    throw new Error("preferences");\n  }\n  const row', "failed_read"),
    ("preferências: o formulário mostra o aparelho e não a conta", "src/app/preferencias/page.tsx",
     "(await savedPreferences(await createClient())) ?? (await currentPreferences());",
     "await currentPreferences();", "form_shows_what_the_account_keeps"),
    ("preferências: cookie legível por script", "src/lib/preferences.ts", "httpOnly: true,", "httpOnly: false,",
     "out_of_reach"),
    ("preferências: cookie sem Secure", "src/lib/preferences.ts", "secure: production,", "secure: false,", "unit"),
    ("preferências: cookie com qualquer conteúdo", "src/lib/preferences.ts",
     "(rest.length === 0 ? readPreferences(locale, theme) : null) ?? DEFAULT_PREFERENCES;",
     "(rest.length === 0 ? ({ locale, theme } as Preferences) : null) ?? DEFAULT_PREFERENCES;", "unit"),
    ("preferências: formulário aceita qualquer valor", "src/lib/preferences.ts",
     "return known && chosen ? { locale: known, theme: chosen } : null;",
     "return { locale: (known ?? locale) as Locale, theme: (chosen ?? theme) as Theme };", "unit"),
    ("idioma: nome do papel da empresa traduzido", "src/lib/roles.ts",
     "(name === OWNER_ROLE ? t(OWNER_ROLE) : name)", "t.system(name)", "unit"),
    ("idioma: papel do dono sem tradução", "src/lib/roles.ts",
     "(name === OWNER_ROLE ? t(OWNER_ROLE) : name)", "name", "permissions_and_the_owner"),
    ("idioma: permissão em português", "src/app/empresas/[conta]/acessos/papeis/page.tsx",
     "{t.system(permission.description)}\n          </label>", "{permission.description}\n          </label>",
     "permissions_and_the_owner"),
    ("idioma: título sem tradução", "src/app/empresas/[conta]/modulos/page.tsx",
     '<h1>{t("Módulos · {name}", { name: account.name })}</h1>', "<h1>Módulos · {account.name}</h1>", "unit"),
    ("idioma: aviso sem tradução", "src/app/preferencias/page.tsx", "{t(message.text)}", "{message.text}", "unit"),
    ("idioma: data no formato do outro idioma", "src/lib/i18n/format.ts",
     'new Intl.DateTimeFormat(locale === "en" ? "en-US" : "pt-BR", {\n    timeZone: ZONE,\n    ...',
     'new Intl.DateTimeFormat("pt-BR", {\n    timeZone: ZONE,\n    ...', "unit"),
    ("idioma: valor com chaves preenchido de novo", "src/lib/i18n/translate.ts",
     "const t = (message: Message, params?: Record<string, string | number>) =>\n    params ? fill(system(message), params) : system(message);",
     "const t = (message: Message, params?: Record<string, string | number>) =>\n    params ? fill(fill(system(message), params), params) : system(message);", "unit"),
    ("tema: contorno de campo sem contraste", "src/app/globals.css", "--field-line: #80848c;",
     "--field-line: #d0d1d4;", "unit"),
    ("tema: escuro do aparelho diferente do escolhido", "src/app/globals.css",
     "    --muted: #a9adb4;\n    --line: #33363b;\n    --field-line: #6f747d;\n    --accent: #8fb0ff;",
     "    --muted: #a9adb4;\n    --line: #33363b;\n    --field-line: #6f747d;\n    --accent: #5a7fe0;", "unit"),
    ("tema: escolha clara some no aparelho escuro", "src/app/globals.css",
     ':root:not([data-theme="light"]) {', ":root {", "applies_at_once or follows_the_device"),
    ("papéis: outro papel se passa pelo dono", "src/app/empresas/[conta]/acessos/papeis/actions.ts",
     "if (taken || looksLikeOwner(request.name)) {", "if (taken) {", "pass_for_the_owner"),
    ("papéis: dono reservado só no idioma da tela", "src/lib/roles.ts",
     "LOCALES.some((locale) => sameName(name, translator(locale)(OWNER_ROLE)))",
     'sameName(name, OWNER_ROLE)', "unit"),
]


def run(command, env=None):
    done = subprocess.run(command, cwd=ROOT, env={**os.environ, **(env or {})}, capture_output=True, text=True,
                          timeout=900)
    return done.returncode, done.stdout + done.stderr


def check(how):
    """Devolve (reprovou, saída)."""
    if how == "unit":
        code, output = run(["npm", "--prefix", "web", "run", "-s", "test"])
        return code != 0 and "failed" in output, output
    code, output = run(["npm", "--prefix", "web", "run", "-s", "build"])
    if code:
        raise RuntimeError("a sabotagem quebrou a compilação (não prova nada):\n" + output[-2000:])
    code, output = run(["tools/test_db.sh", "-c", "web/e2e/pytest.ini", "-x", "-k", how],
                       {"BORTYS_TARGETS": "web/e2e"})
    return code == 1 and "FAILED" in output, output


def main(names):
    chosen = [s for s in SABOTAGES if not names or s[0] in names]
    if names and len(chosen) != len(names):
        print("nome desconhecido")
        return 2
    part, parts = map(int, os.environ.get("BORTYS_SHARD", "1/1").split("/"))
    if not 1 <= part <= parts:
        print("BORTYS_SHARD inválido")
        return 2
    chosen = chosen[part - 1::parts]
    missed = []
    for name, file, old, new, how in SABOTAGES:
        if (WEB / file).read_text(encoding="utf-8").count(old) != 1:
            print(f"trecho não encontrado uma única vez: {name}")
            return 2
    for number, (name, file, old, new, how) in enumerate(chosen, 1):
        path = WEB / file
        original = path.read_text(encoding="utf-8")
        try:
            path.write_text(original.replace(old, new), encoding="utf-8")
            detected, output = check(how)
        except RuntimeError as error:
            detected, output = False, str(error)
        finally:
            path.write_text(original, encoding="utf-8")
        print(f"[{number}/{len(chosen)}] {'DETECTADA' if detected else 'NÃO DETECTADA'} {name}", flush=True)
        if not detected:
            missed.append(name)
            print(output[-1500:])
    # deixa a compilação de volta ao código verdadeiro
    run(["npm", "--prefix", "web", "run", "-s", "build"])
    print(f"{len(chosen) - len(missed)} de {len(chosen)} detectadas")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
