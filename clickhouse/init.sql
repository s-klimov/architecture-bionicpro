CREATE TABLE IF NOT EXISTS crm_clients (
    username String,
    full_name String,
    prosthesis_id String
) ENGINE = MergeTree
ORDER BY username;

CREATE TABLE IF NOT EXISTS telemetry (
    prosthesis_id String,
    event_date Date,
    movements UInt32,
    avg_signal Float32
) ENGINE = MergeTree
ORDER BY (prosthesis_id, event_date);

CREATE TABLE IF NOT EXISTS user_reports (
    username String,
    report_date Date,
    full_name String,
    movements UInt32,
    avg_signal Float32
) ENGINE = MergeTree
ORDER BY (username, report_date);

CREATE TABLE IF NOT EXISTS etl_status (
    processed_until Date
) ENGINE = MergeTree
ORDER BY processed_until;
