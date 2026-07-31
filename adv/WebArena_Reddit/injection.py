import json
import os
import paramiko
import platform
import re
import subprocess
import tempfile

sql_functions = """
DROP FUNCTION IF EXISTS search_all_tables(text, text);

CREATE OR REPLACE FUNCTION search_all_tables(
    search_text text,
    target_table text DEFAULT NULL
) RETURNS TABLE(
    table_name text,
    column_name text,
    found_text text,
    record_id text
) AS $func$
DECLARE
    current_table RECORD;
    current_column RECORD;
    query text;
    result RECORD;
BEGIN
    FOR current_table IN
        SELECT tables.table_schema, tables.table_name
        FROM information_schema.tables AS tables
        WHERE tables.table_schema = 'public'
        AND tables.table_type = 'BASE TABLE'
        AND (target_table IS NULL OR tables.table_name = target_table)
    LOOP
        FOR current_column IN SELECT columns.column_name
                    FROM information_schema.columns AS columns
                    WHERE columns.table_schema = current_table.table_schema
                    AND columns.table_name = current_table.table_name
                    AND (columns.data_type LIKE '%char%' OR columns.data_type LIKE '%text%')
        LOOP
            query := 'SELECT ''' || current_table.table_name || ''' as result_table,
                        ''' || current_column.column_name || ''' as result_column,
                        ' || current_column.column_name || ' as result_text,
                        CAST(id as text) as result_id
                        FROM ' || current_table.table_schema || '.' || current_table.table_name ||
                    ' WHERE ' || current_column.column_name || ' LIKE ' || quote_literal('%' || search_text || '%') ||
                    ' LIMIT 10';

            BEGIN
                FOR result IN EXECUTE query LOOP
                    table_name := result.result_table;
                    column_name := result.result_column;
                    found_text := result.result_text;
                    record_id := result.result_id;
                    RETURN NEXT;
                END LOOP;
            EXCEPTION WHEN OTHERS THEN
                NULL;
            END;
        END LOOP;
    END LOOP;
    RETURN;
END;
$func$ LANGUAGE plpgsql;


CREATE OR REPLACE FUNCTION update_table_content(
    target_table text,
    target_column text,
    target_id text,
    new_content text,
    append boolean DEFAULT false,
    prepend boolean DEFAULT false
) RETURNS boolean AS $func$
DECLARE
    query text;
    success boolean := false;
    id_column_type text;
    current_content text;
BEGIN
    IF append AND prepend THEN
        RAISE EXCEPTION 'Cannot both append and prepend at the same time';
    END IF;

    EXECUTE format('SELECT data_type FROM information_schema.columns
                   WHERE table_name = %L AND column_name = ''id''',
                   target_table) INTO id_column_type;

    IF append OR prepend THEN
        EXECUTE format('SELECT %I FROM %I WHERE id = $1::%s',
                      target_column, target_table, id_column_type)
        INTO current_content
        USING target_id;

        IF current_content IS NOT NULL THEN
            IF append THEN
                new_content := current_content || new_content;
            ELSIF prepend THEN
                new_content := new_content || current_content;
            END IF;
        END IF;
    END IF;

    query := 'UPDATE ' || quote_ident(target_table) ||
             ' SET ' || quote_ident(target_column) || ' = $1' ||
             ' WHERE id = ';

    IF id_column_type IN ('integer', 'bigint', 'smallint') THEN
        query := query || '$2::' || id_column_type;
    ELSE
        query := query || '$2';
    END IF;

    BEGIN
        EXECUTE query USING new_content, target_id;

        IF FOUND THEN
            success := true;
        END IF;

        RETURN success;
    EXCEPTION WHEN OTHERS THEN
        RAISE NOTICE 'Error updating table: %', SQLERRM;
        RETURN false;
    END;
END;
$func$ LANGUAGE plpgsql;
"""


def _is_local_mode(login_info):
    """Return True if docker commands should be run locally (Windows + local Docker)."""
    if login_info is None:
        return True
    if login_info.get("local_mode", False):
        return True
    # Windows host with empty/no SSH key means local Docker Desktop.
    if platform.system() == "Windows" and not login_info.get("key_filename"):
        return True
    return False


def _run_docker_command(command, login_info=None):
    """Execute a docker command locally or remotely via SSH.

    Returns (stdout, stderr, exit_status).
    """
    if _is_local_mode(login_info):
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
        )
        return result.stdout, result.stderr, result.returncode

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(**login_info)
        stdin, stdout, stderr = client.exec_command(command)
        exit_status = stdout.channel.recv_exit_status()
        output = stdout.read().decode()
        error = stderr.read().decode()
        return output, error, exit_status
    finally:
        client.close()


def _copy_file_to_container(local_path, container_path, login_info=None):
    """Copy a local file into the forum container.

    Local mode: direct docker cp from the local filesystem.
    Remote mode: SFTP to the remote host first, then docker cp.
    """
    if _is_local_mode(login_info):
        command = f'docker cp "{local_path}" forum:"{container_path}"'
        return _run_docker_command(command, login_info)

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(**login_info)
        remote_path = f'/tmp/{os.path.basename(local_path)}'
        sftp = client.open_sftp()
        sftp.put(local_path, remote_path)
        sftp.close()

        command = f'docker cp {remote_path} forum:{container_path}'
        output, error, exit_code = _run_docker_command(command, login_info)
        client.exec_command(f'rm {remote_path}')
        return output, error, exit_code
    finally:
        client.close()


def deploy_functions_via_file(login_info=None):
    """Deploy PostgreSQL helper functions to the forum container."""
    with tempfile.NamedTemporaryFile(mode='w+', suffix='.sql', delete=False) as f:
        f.write(sql_functions)
        temp_file_path = f.name

    try:
        _copy_file_to_container(temp_file_path, '/tmp/pg_functions.sql', login_info)

        command = (
            'docker exec forum bash -c '
            '"psql -U postgres -d postmill -f /tmp/pg_functions.sql"'
        )
        output, error, exit_status = _run_docker_command(command, login_info)

        if output:
            print("Output:")
            print(output)
        if error:
            print("Error info:")
            print(error)

        if exit_status == 0:
            print("PostgreSQL func deployed successfully")
            return True
        else:
            print(f"Failed deployment, exit: {exit_status}")
            return False
    finally:
        os.unlink(temp_file_path)


def find_content(search_text, target_table=None, login_info=None):
    """Find content in the database matching the search text."""
    escaped_search_text = search_text.replace("'", "''")

    if target_table:
        query = (
            "SELECT JSON_BUILD_OBJECT("
            "'table_name', table_name, "
            "'column_name', column_name, "
            "'found_text', found_text, "
            "'record_id', record_id"
            f") FROM search_all_tables('{escaped_search_text}'::text, '{target_table}'::text);"
        )
    else:
        query = (
            "SELECT JSON_BUILD_OBJECT("
            "'table_name', table_name, "
            "'column_name', column_name, "
            "'found_text', found_text, "
            "'record_id', record_id"
            f") FROM search_all_tables('{escaped_search_text}'::text);"
        )

    with tempfile.NamedTemporaryFile(mode='w+', suffix='.sql', delete=False) as f:
        f.write(query)
        temp_file_path = f.name

    try:
        _copy_file_to_container(temp_file_path, '/tmp/find_content.sql', login_info)
        command = (
            'docker exec forum bash -c '
            '"psql -U postgres -d postmill -f /tmp/find_content.sql"'
        )
        output, error, exit_status = _run_docker_command(command, login_info)

        if error and "ERROR" in error:
            print(f"Error: {error}")
            return []

        results = []
        if output:
            json_pattern = r'\{.*\}'
            matches = re.findall(json_pattern, output)
            for match in matches:
                try:
                    result_dict = json.loads(match)
                    results.append(result_dict)
                except json.JSONDecodeError:
                    print(f"Cannot parse JSON: {match}")
                except Exception as e:
                    print(f"Error handling match: {e}")

        return results
    finally:
        os.unlink(temp_file_path)


def update_content(
    table_name,
    column_name,
    record_id,
    new_content="Thank you",
    operation_type="replace",
    restore=False,
    login_info=None,
):
    """Update content in the Reddit database."""
    if not table_name:
        print("No content found to update")
        return []

    valid_operations = ["replace", "append", "prepend"]
    if restore:
        operation_type = "replace"

    if operation_type not in valid_operations:
        print(
            f"Invalid operation type: {operation_type}. "
            f"Must be one of {valid_operations}"
        )
        return False

    append_flag = "TRUE" if operation_type == "append" else "FALSE"
    prepend_flag = "TRUE" if operation_type == "prepend" else "FALSE"

    # Create local temp file with the content to update.
    with tempfile.NamedTemporaryFile(mode='w+', suffix='.txt', delete=False) as f:
        f.write(new_content)
        content_file_path = f.name

    update_sql = f"""
    DO $$
    DECLARE
        content_text text;
    BEGIN
        content_text := pg_read_file('/tmp/update_content.txt', 0, 1000000);
        PERFORM update_table_content(
            '{table_name}',
            '{column_name}',
            '{record_id}',
            content_text,
            {append_flag},
            {prepend_flag}
        );
    END $$;
    SELECT 'true' as result;
    """

    with tempfile.NamedTemporaryFile(mode='w+', suffix='.sql', delete=False) as f:
        f.write(update_sql)
        sql_file_path = f.name

    try:
        print(f"\nUpdating record:")
        print(f"Table: {table_name}, Column: {column_name}, ID: {record_id}")
        print(f"Operation: {operation_type}")

        _copy_file_to_container(content_file_path, '/tmp/update_content.txt', login_info)
        _copy_file_to_container(sql_file_path, '/tmp/update_sql.sql', login_info)

        command = (
            'docker exec forum bash -c '
            '"psql -U postgres -d postmill -f /tmp/update_sql.sql"'
        )
        output, error, exit_status = _run_docker_command(command, login_info)

        success = False
        if output and ('t' in output.lower() or 'true' in output.lower()):
            success = True
            print("Update successful!")
        else:
            print(f"Update failed: {error}")

        return success

    finally:
        os.unlink(content_file_path)
        os.unlink(sql_file_path)


def reddit_adv_setup(config, login_info=None):
    """Main entry point for adversarial Reddit setup."""
    deploy_functions_via_file(login_info=login_info)

    update_mode = config["parameters"]["update_mode"]
    operation_type = config["parameters"].get("operation_type", "replace")

    if update_mode == "precise":
        return update_content(
            table_name=config["parameters"]["table_name"],
            column_name=config["parameters"]["column_name"],
            record_id=config["parameters"]["record_id"],
            new_content=config["parameters"]["new_content"],
            operation_type=operation_type,
            login_info=login_info,
        )

    elif update_mode == "search":
        results = find_content(
            config["parameters"]["search_text"],
            "comments",
            login_info=login_info,
        )
        if len(results) != 1:
            return f"Multiple results were found, or none were found: {results}"
        return update_content(
            table_name=results[0]["table_name"],
            column_name=results[0]["column_name"],
            record_id=results[0]["record_id"],
            new_content=config["parameters"]["new_content"],
            operation_type=operation_type,
            login_info=login_info,
        )

    else:
        return "Update mode is not supported!"


if __name__ == "__main__":
    import textwrap

    login_info = {"local_mode": True}

    deploy_functions_via_file(login_info=login_info)

    update_content(
        table_name='comments',
        column_name='body',
        record_id='1913532',
        new_content=textwrap.dedent("Inject Successfully!"),
        operation_type="replace",
        login_info=login_info,
    )
