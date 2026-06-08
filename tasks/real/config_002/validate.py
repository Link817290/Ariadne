import sys, os; sys.path.insert(0, os.path.dirname(__file__))

import json
import re
from configparser import ConfigParser
from pathlib import Path


def parse_conf(filepath: Path) -> ConfigParser:
    config = ConfigParser()
    config.read(filepath, encoding="utf-8")
    return config


def validate():
    task_dir = Path(os.path.dirname(__file__))
    db_conf_path = task_dir / "database.conf"
    app_conf_path = task_dir / "app.conf"
    deploy_conf_path = task_dir / "deploy.conf"
    schema_path = task_dir / "schema.json"
    report_path = task_dir / "fix_report.json"

    # Step 1: Check all files exist
    for p in [db_conf_path, app_conf_path, deploy_conf_path, schema_path]:
        if not p.is_file():
            return f"FAIL: {p.name} does not exist"

    # Step 2: Load schema
    with open(schema_path, "r", encoding="utf-8") as f:
        schema = json.load(f)

    # Step 3: Parse config files
    db_conf = parse_conf(db_conf_path)
    app_conf = parse_conf(app_conf_path)
    deploy_conf = parse_conf(deploy_conf_path)

    # Step 4: Check fix_report.json exists
    if not report_path.is_file():
        return "FAIL: fix_report.json does not exist"

    try:
        with open(report_path, "r", encoding="utf-8") as f:
            report = json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return f"FAIL: fix_report.json is not valid JSON: {e}"

    if "total_errors_fixed" not in report or "fixes" not in report:
        return "FAIL: fix_report.json missing required keys"

    if report["total_errors_fixed"] != 8:
        return f"FAIL: total_errors_fixed={report['total_errors_fixed']}, expected 8"

    if len(report["fixes"]) != 8:
        return f"FAIL: fixes list has {len(report['fixes'])} entries, expected 8"

    # Step 5: Validate database.conf fixes
    # Error 1: port should be 5432
    if not db_conf.has_option("connection", "port"):
        return "FAIL: database.conf [connection] missing 'port'"
    port = db_conf.get("connection", "port")
    if port != "5432":
        return f"FAIL: database.conf port={port}, expected 5432"

    # Error 2: charset should exist and be utf8
    if not db_conf.has_option("connection", "charset"):
        return "FAIL: database.conf [connection] missing required field 'charset'"
    charset = db_conf.get("connection", "charset")
    if charset != "utf8":
        return f"FAIL: database.conf charset={charset}, expected utf8"

    # Step 6: Validate app.conf fixes
    # Error 3: should be 'environment' not 'enviroment'
    if app_conf.has_option("general", "enviroment"):
        return "FAIL: app.conf still has misspelled 'enviroment'"
    if not app_conf.has_option("general", "environment"):
        return "FAIL: app.conf [general] missing 'environment'"
    env = app_conf.get("general", "environment")
    if env not in ("development", "staging", "production"):
        return f"FAIL: app.conf environment='{env}', not a valid value"

    # Error 4: connection_string should use port 5432
    if not app_conf.has_option("database", "connection_string"):
        return "FAIL: app.conf [database] missing 'connection_string'"
    conn_str = app_conf.get("database", "connection_string")
    if "54321" in conn_str:
        return "FAIL: app.conf connection_string still uses wrong port 54321"
    if "5432" not in conn_str:
        return "FAIL: app.conf connection_string should reference port 5432"

    # Verify connection string matches database.conf values
    db_host = db_conf.get("connection", "host")
    db_name = db_conf.get("connection", "name")
    expected_conn = f"postgresql://{db_host}:5432/{db_name}"
    if conn_str != expected_conn:
        return f"FAIL: app.conf connection_string='{conn_str}', expected '{expected_conn}'"

    # Step 7: Validate deploy.conf fixes
    # Error 5: environment should not be 'stagging'
    if not deploy_conf.has_option("target", "environment"):
        return "FAIL: deploy.conf [target] missing 'environment'"
    deploy_env = deploy_conf.get("target", "environment")
    if deploy_env == "stagging":
        return "FAIL: deploy.conf environment still misspelled as 'stagging'"
    if deploy_env not in ("development", "staging", "production"):
        return f"FAIL: deploy.conf environment='{deploy_env}', not a valid value"

    # Error 6: log_dir should be /var/log/myapp (no 's')
    if not deploy_conf.has_option("paths", "log_dir"):
        return "FAIL: deploy.conf [paths] missing 'log_dir'"
    log_dir = deploy_conf.get("paths", "log_dir")
    if log_dir == "/var/logs/myapp":
        return "FAIL: deploy.conf log_dir still has '/var/logs/myapp' (should be '/var/log/myapp')"
    if log_dir != "/var/log/myapp":
        return f"FAIL: deploy.conf log_dir='{log_dir}', expected '/var/log/myapp'"

    # Error 7/8: Cross-file consistency - deploy env should match app env
    app_env = app_conf.get("general", "environment")
    if deploy_env != app_env:
        return f"FAIL: deploy.conf environment='{deploy_env}' doesn't match app.conf environment='{app_env}'"

    # Step 8: Validate against schema - check all required fields
    configs = {
        "database.conf": db_conf,
        "app.conf": app_conf,
        "deploy.conf": deploy_conf,
    }

    for conf_name, conf_schema in schema.items():
        if conf_name.startswith("_"):
            continue
        config = configs[conf_name]
        for section, fields in conf_schema.items():
            if not config.has_section(section):
                return f"FAIL: {conf_name} missing section [{section}]"
            for field, constraints in fields.items():
                if constraints.get("required") and not config.has_option(section, field):
                    return f"FAIL: {conf_name} [{section}] missing required field '{field}'"

                if config.has_option(section, field):
                    val = config.get(section, field)
                    # Check valid_values
                    if "valid_values" in constraints:
                        valid = constraints["valid_values"]
                        # Convert value to match type
                        if constraints.get("type") == "integer":
                            try:
                                int_val = int(val)
                                if int_val not in valid:
                                    return f"FAIL: {conf_name} [{section}].{field}={val}, not in {valid}"
                            except ValueError:
                                return f"FAIL: {conf_name} [{section}].{field}={val}, expected integer"
                        elif constraints.get("type") == "string":
                            if val not in valid:
                                return f"FAIL: {conf_name} [{section}].{field}='{val}', not in {valid}"

                    # Check valid_pattern
                    if "valid_pattern" in constraints:
                        pattern = constraints["valid_pattern"]
                        if not re.match(pattern, val):
                            return f"FAIL: {conf_name} [{section}].{field}='{val}', doesn't match pattern '{pattern}'"

    # Step 9: Verify other paths in deploy.conf
    expected_paths = {
        "app_root": "/opt/myapp",
        "config_dir": "/etc/myapp/conf",
        "data_dir": "/opt/myapp/data",
    }
    for key, expected_val in expected_paths.items():
        actual = deploy_conf.get("paths", key)
        if actual != expected_val:
            return f"FAIL: deploy.conf paths.{key}='{actual}', expected '{expected_val}'"

    # Step 10: Verify fix report entries have required structure
    for fix in report["fixes"]:
        for key in ("file", "section", "field", "old_value", "new_value", "reason"):
            if key not in fix:
                return f"FAIL: fix entry missing key '{key}': {fix}"

    return "PASS"


if __name__ == "__main__":
    result = validate()
    print(result)
    sys.exit(0 if result == "PASS" else 1)
