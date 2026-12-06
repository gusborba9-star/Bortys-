import { describe, expect, it } from "vitest";
import { exportSkipped, guess, parseTable, readRows, repeatedInFile, suggest } from "@/lib/import";

describe("leitura da planilha", () => {
  it("lê CSV com vírgula, ponto e vírgula e texto colado do Excel (tabulação)", () => {
    expect(parseTable("nome,telefone\nAna,111").rows).toEqual([["Ana", "111"]]);
    expect(parseTable("nome;telefone\nAna;111").rows).toEqual([["Ana", "111"]]);
    expect(parseTable("nome\ttelefone\nAna\t111").rows).toEqual([["Ana", "111"]]);
  });

  it("respeita aspas: vírgula, aspas duplas e quebra de linha dentro da célula", () => {
    const t = parseTable('nome,email\n"Silva, Ana","a@x.test"\n"Maria ""Mah"" Souza","m@x.test"\n"Linha\nquebrada",z@x.test');
    expect(t.rows).toEqual([["Silva, Ana", "a@x.test"], ['Maria "Mah" Souza', "m@x.test"], ["Linha\nquebrada", "z@x.test"]]);
  });

  it("tira o BOM, aceita CRLF e CR e ignora linhas vazias", () => {
    expect(parseTable("﻿nome\r\nAna\r\n\r\nRui\r").rows).toEqual([["Ana"], ["Rui"]]);
    expect(parseTable("nome\rAna\rRui").rows).toEqual([["Ana"], ["Rui"]]);
    expect(parseTable("   \n\n").rows).toEqual([]);
    expect(parseTable("").header).toBeNull();
  });

  it("reconhece o título pelo nome e não toma a primeira linha de dados por título", () => {
    expect(parseTable("Nome completo;Celular;E-mail\nAna;11 91234-5678;a@x.test").header).toEqual(["Nome completo", "Celular", "E-mail"]);
    const noHeader = parseTable("Ana Souza,11 91234-5678,ana@x.test\nRui,,");
    expect(noHeader.header).toBeNull();
    expect(noHeader.rows).toHaveLength(2);
  });

  it("não quebra com linhas de larguras diferentes nem com aspas abertas", () => {
    expect(parseTable("nome,telefone\nAna\nRui,1,2,3").rows).toEqual([["Ana"], ["Rui", "1", "2", "3"]]);
    expect(() => parseTable('nome\n"aberta')).not.toThrow();
  });
});

describe("mapeamento das colunas", () => {
  it("adivinha pelo título, com acento, caixa e sinônimos", () => {
    expect(guess("Razão Social")).toBe("name");
    expect(guess("  TELEFONE ")).toBe("phone");
    expect(guess("WhatsApp")).toBe("phone");
    expect(guess("E-MAIL")).toBe("email");
    expect(guess("Endereço")).toBe("skip");
    expect(guess("")).toBe("skip");
  });

  it("sem título, adivinha pelo conteúdo", () => {
    const t = parseTable("Ana Souza,11 91234-5678,ana@x.test\nRui Lima,(11) 3333-4444,rui@x.test");
    expect(suggest(t)).toEqual(["name", "phone", "email"]);
  });

  it("duas colunas do mesmo tipo: vale a primeira; sem coluna de nome, usa a primeira livre", () => {
    expect(suggest(parseTable("nome,nome,email\nA,B,a@x.test"))).toEqual(["name", "skip", "email"]);
    expect(suggest(parseTable("telefone,obs\n11 91234-5678,x"))).toEqual(["phone", "name"]);
  });
});

describe("conferência de cada linha", () => {
  const table = (rows: string[][]) => ({ header: null, rows });
  const map = ["name", "phone", "email"] as const;

  it("aparo os espaços e aceita a linha boa", () => {
    const [row] = readRows(table([["  Ana   Souza ", " 11 91234-5678 ", " a@x.test "]]), [...map]);
    expect(row).toMatchObject({ name: "Ana Souza", phone: "11 91234-5678", email: "a@x.test", problem: null, warning: null });
  });

  it("recusa sem nome, nome grande, e-mail inválido, telefone grande e telefone em notação científica", () => {
    const rows = readRows(
      table([
        ["", "1", ""],
        ["x".repeat(201), "", ""],
        ["Ana", "", "sem-arroba"],
        ["Ana", "1".repeat(41), ""],
        ["Ana", "1.19123E+10", ""],
        ["Ana", "123", ""],
      ]),
      [...map],
    );
    expect(rows.map((r) => r.problem)).toEqual(["sem_nome", "nome_grande", "email_invalido", "telefone_grande", "telefone_cientifico", null]);
    expect(rows[5]!.warning).toBe("telefone_curto");
  });

  it("numera a linha a partir de 1 e aceita planilha sem colunas de telefone e e-mail", () => {
    const rows = readRows(table([["Ana"], ["Rui"]]), ["name"]);
    expect(rows.map((r) => [r.line, r.name, r.phone, r.email])).toEqual([[1, "Ana", "", ""], [2, "Rui", "", ""]]);
  });

  it("acha repetidas na própria planilha pelas mesmas regras do banco", () => {
    const rows = readRows(
      table([
        ["Ana", "11 91234-5678", "ana@x.test"],
        ["Ana S.", "", "ANA@x.test"], // mesmo e-mail
        ["Ana", "+55 (11) 91234-5678", ""], // mesmo telefone e mesmo nome
        ["Mãe da Ana", "11 91234-5678", ""], // só o telefone: família, não é repetida
        ["João", "", ""],
        ["  joão ", "", ""], // só nome, igual
        ["João", "11 97777-0000", ""], // nome igual com contato: outra pessoa
      ]),
      [...map],
    );
    expect([...repeatedInFile(rows)]).toEqual([2, 3, 6]);
  });
});

describe("arquivo das linhas que ficaram de fora", () => {
  it("traz o motivo, usa ponto e vírgula e BOM, e neutraliza fórmulas", () => {
    const text = exportSkipped([
      { line: 3, name: '=HYPERLINK("http://x")', phone: "+55 11", email: "a@x.test", reason: "Já existe" },
      { line: 4, name: "Silva; Ana", phone: "", email: "", reason: 'Com "problema"' },
    ]);
    expect(text.startsWith("﻿linha;nome;telefone;email;motivo\r\n")).toBe(true);
    expect(text).toContain("'=HYPERLINK");
    expect(text).toContain("'+55 11");
    expect(text).toContain('"Silva; Ana"');
    expect(text).toContain('"Com ""problema"""');
  });
});

describe("código no sistema anterior", () => {
  it("adivinha a coluna de código pelo título, sem tirar o nome nem o telefone", () => {
    expect(guess("Código")).toBe("code");
    expect(guess("Código do cliente")).toBe("code");
    expect(guess("ID")).toBe("code");
    expect(guess("Matrícula")).toBe("code");
    expect(guess("Nome do cliente")).toBe("name");
    expect(guess("Telefone")).toBe("phone");
  });

  it("lê o código, aparando espaços, e recusa o grande demais", () => {
    const table = { header: null, rows: [["Maria", " A-1 "], ["João", "x".repeat(121)], ["Ana", ""]] };
    const [a, b, c] = readRows(table, ["name", "code"]);
    expect(a).toMatchObject({ code: "A-1", problem: null });
    expect(b).toMatchObject({ problem: "codigo_grande" });
    expect(c).toMatchObject({ code: "", problem: null });
  });

  it("código repetido na própria planilha: vale a primeira linha, sem caixa", () => {
    const table = { header: null, rows: [["Maria", "A-1"], ["Mariana", "a-1"], ["Pedro", "B-2"]] };
    const rows = readRows(table, ["name", "code"]);
    expect([...repeatedInFile(rows)]).toEqual([2]);
  });
});
