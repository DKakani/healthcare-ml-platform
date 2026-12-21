-- Generated from generator/schema.py by python -m generator.build_docs. Not yet run on Redshift.
-- Run once, after the tables exist. Each client role sees only its own schemas and the shared codes.

CREATE ROLE client_1_read;
GRANT USAGE ON SCHEMA shared, client_1_gold TO ROLE client_1_read;
GRANT SELECT ON ALL TABLES IN SCHEMA shared, client_1_gold TO ROLE client_1_read;
CREATE ROLE client_1_load;
GRANT USAGE ON SCHEMA shared TO ROLE client_1_load;
GRANT SELECT ON ALL TABLES IN SCHEMA shared TO ROLE client_1_load;
GRANT USAGE, CREATE ON SCHEMA client_1_silver, client_1_gold TO ROLE client_1_load;
GRANT ALL ON ALL TABLES IN SCHEMA client_1_silver, client_1_gold TO ROLE client_1_load;

CREATE ROLE client_2_read;
GRANT USAGE ON SCHEMA shared, client_2_gold TO ROLE client_2_read;
GRANT SELECT ON ALL TABLES IN SCHEMA shared, client_2_gold TO ROLE client_2_read;
CREATE ROLE client_2_load;
GRANT USAGE ON SCHEMA shared TO ROLE client_2_load;
GRANT SELECT ON ALL TABLES IN SCHEMA shared TO ROLE client_2_load;
GRANT USAGE, CREATE ON SCHEMA client_2_silver, client_2_gold TO ROLE client_2_load;
GRANT ALL ON ALL TABLES IN SCHEMA client_2_silver, client_2_gold TO ROLE client_2_load;

CREATE ROLE client_3_read;
GRANT USAGE ON SCHEMA shared, client_3_gold TO ROLE client_3_read;
GRANT SELECT ON ALL TABLES IN SCHEMA shared, client_3_gold TO ROLE client_3_read;
CREATE ROLE client_3_load;
GRANT USAGE ON SCHEMA shared TO ROLE client_3_load;
GRANT SELECT ON ALL TABLES IN SCHEMA shared TO ROLE client_3_load;
GRANT USAGE, CREATE ON SCHEMA client_3_silver, client_3_gold TO ROLE client_3_load;
GRANT ALL ON ALL TABLES IN SCHEMA client_3_silver, client_3_gold TO ROLE client_3_load;

CREATE ROLE client_4_read;
GRANT USAGE ON SCHEMA shared, client_4_gold TO ROLE client_4_read;
GRANT SELECT ON ALL TABLES IN SCHEMA shared, client_4_gold TO ROLE client_4_read;
CREATE ROLE client_4_load;
GRANT USAGE ON SCHEMA shared TO ROLE client_4_load;
GRANT SELECT ON ALL TABLES IN SCHEMA shared TO ROLE client_4_load;
GRANT USAGE, CREATE ON SCHEMA client_4_silver, client_4_gold TO ROLE client_4_load;
GRANT ALL ON ALL TABLES IN SCHEMA client_4_silver, client_4_gold TO ROLE client_4_load;

CREATE ROLE client_5_read;
GRANT USAGE ON SCHEMA shared, client_5_gold TO ROLE client_5_read;
GRANT SELECT ON ALL TABLES IN SCHEMA shared, client_5_gold TO ROLE client_5_read;
CREATE ROLE client_5_load;
GRANT USAGE ON SCHEMA shared TO ROLE client_5_load;
GRANT SELECT ON ALL TABLES IN SCHEMA shared TO ROLE client_5_load;
GRANT USAGE, CREATE ON SCHEMA client_5_silver, client_5_gold TO ROLE client_5_load;
GRANT ALL ON ALL TABLES IN SCHEMA client_5_silver, client_5_gold TO ROLE client_5_load;

CREATE ROLE client_6_read;
GRANT USAGE ON SCHEMA shared, client_6_gold TO ROLE client_6_read;
GRANT SELECT ON ALL TABLES IN SCHEMA shared, client_6_gold TO ROLE client_6_read;
CREATE ROLE client_6_load;
GRANT USAGE ON SCHEMA shared TO ROLE client_6_load;
GRANT SELECT ON ALL TABLES IN SCHEMA shared TO ROLE client_6_load;
GRANT USAGE, CREATE ON SCHEMA client_6_silver, client_6_gold TO ROLE client_6_load;
GRANT ALL ON ALL TABLES IN SCHEMA client_6_silver, client_6_gold TO ROLE client_6_load;

-- 'ALL TABLES' covers only tables that exist now. Repeat the gold SELECT grants after adding gold tables.
