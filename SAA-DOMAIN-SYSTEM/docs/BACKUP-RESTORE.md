# Backup and restore

Run `python scripts/backup.py` with `SAA_DATABASE` set. The JSON backup contains domain metadata, ownership challenge values, and DNS records; treat it as sensitive.

Restore is an authenticated admin-only `PUT /api/restore` with the JSON object. Restore is additive and skips domains already present; it does not delete existing data. Back up the database file and test restore into a separate database before production use. Encrypt off-host backups.
