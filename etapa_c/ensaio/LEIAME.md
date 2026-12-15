# Ensaio em ambiente descartável (nada de produção)
- `plataforma_ddl_real.sql`: esquema (sem dados) de auth/storage/supabase_migrations lido do banco hospedado por consulta só de leitura.
- `seed_origem.py`: monta a origem (71 migrations + dados sintéticos de negócio + contas/MFA/sessões sintéticas). Precisa do repositório (tests/conftest.py).
- `deteccao.sh`: 30 alterações isoladas + 2 controles, para provar que a verificação detecta.
Rodou em PostgreSQL 16 local com senha (scram). Não rodou em PG17, nem com o GoTrue real (veja o relatório).
