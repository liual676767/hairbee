#!/usr/bin/env bash
# Restore to an empty, isolated validation database only.
set -euo pipefail
umask 077
[[ $2 =~ ^hairbee_restore_[0-9]+$ ]]
createdb "$2"
pg_restore --exit-on-error --no-owner --no-acl -d "$2" "$1/db.dump"
mkdir "$2-uploads"
tar --no-same-owner -xzf "$1/uploads.tar.gz" -C "$2-uploads"
psql -X -v ON_ERROR_STOP=1 -d "$2" -c 'SELECT version_num FROM alembic_version;'
