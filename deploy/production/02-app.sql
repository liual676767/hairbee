-- Only mounted into an empty production cluster. Keep the bootstrap password out of API containers.
\getenv app_password HAIRBEE_APP_PASSWORD
CREATE ROLE hairbee_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE CONNECTION LIMIT 26 PASSWORD :'app_password';
GRANT CONNECT ON DATABASE hairbee TO hairbee_app;
GRANT USAGE, CREATE ON SCHEMA public TO hairbee_app;
