import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

export default defineConfig([
  ...nextVitals,
  ...nextTs,
  globalIgnores([".next/**", "next-env.d.ts", "e2e/**"]),
  {
    rules: {
      "react/no-danger": "error",
      "no-console": ["error", { allow: ["error"] }],
      "no-restricted-syntax": [
        "error",
        {
          // getSession lê o cookie sem conferir com ninguém: nunca serve para autorizar
          selector: "MemberExpression[property.name='getSession']",
          message: "Use getUser() ou getClaims(): getSession() não confere o token.",
        },
      ],
    },
  },
]);
