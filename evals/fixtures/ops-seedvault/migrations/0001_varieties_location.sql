-- 2.4.0: where a variety is stored in the vault. Expand only: old releases ignore the column.
ALTER TABLE varieties ADD COLUMN shelf TEXT;
