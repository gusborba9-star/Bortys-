import { describe, expect, it } from "vitest";
import { asTeamTerm, readTeamTerm, TEAM_TERMS, TEAM_WORDS } from "../src/lib/team-term";

const TENANT = "11111111-1111-4111-8111-111111111111";
const form = (data: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(data)) f.set(k, v);
  return f;
};

describe("nome da equipe", () => {
  it("só aceita os nomes da lista e uma empresa válida", () => {
    for (const term of TEAM_TERMS) expect(readTeamTerm(form({ tenant: TENANT, term }))).toEqual({ tenant: TENANT, term });
    for (const term of ["", "dono", "SELLER", "seller; drop table tenants", "__proto__"]) {
      expect(readTeamTerm(form({ tenant: TENANT, term }))).toBeNull();
    }
    expect(readTeamTerm(form({ tenant: "x", term: "seller" }))).toBeNull();
    expect(readTeamTerm(form({ term: "seller" }))).toBeNull();
  });

  it("valor desconhecido volta a «profissional» e todo nome tem as suas palavras", () => {
    expect(asTeamTerm("caregiver")).toBe("caregiver");
    expect(asTeamTerm("qualquer")).toBe("professional");
    expect(asTeamTerm(null)).toBe("professional");
    for (const term of TEAM_TERMS) expect(Object.keys(TEAM_WORDS[term]).sort()).toEqual(["label", "nobody", "portfolio", "responsibles", "without"]);
  });
});
