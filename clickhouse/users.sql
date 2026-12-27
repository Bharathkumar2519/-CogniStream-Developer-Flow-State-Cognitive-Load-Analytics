CREATE USER IF NOT EXISTS cs_ro IDENTIFIED WITH sha256_password BY 'cs_ro_pass';
GRANT SELECT ON cognistream.* TO cs_ro;
