"""
Test end-to-end del servidor MCP.

Arranca el servidor como subproceso REAL, envia mensajes JSON-RPC
por stdin y lee las respuestas por stdout. No hay mocks.

Verifica:
- Protocolo completo: initialize -> tools/list -> ping -> tools/call
- Handshake NDJSON real y framing Content-Length legado
- Anotaciones MCP en tools/list
- Arranque sin credenciales con isError en tools/call
- Las 14 herramientas responden correctamente ante errores de validacion
- Resiliencia: JSON malformado, herramientas inexistentes, IDs invalidos
- UTF-8 multibyte: tildes y enes no corrompen el protocolo
- Mensajes rapidos consecutivos no se pierden
"""
import json
import os
import subprocess
import sys
import unittest

PLUGIN_ROOT = os.path.join(os.path.dirname(__file__), "..")
SERVER_PATH = os.path.join(PLUGIN_ROOT, "servers", "trello-mcp.py")
VALID_API_KEY = "aabbccdd11223344aabbccdd11223344"
VALID_TOKEN = "ATTAaabbccdd11223344aabbccdd11223344iiiiiiiii"
VALID_TRELLO_ID = "507f1f77bcf86cd799439011"
BAD_ID = "../../../etc/passwd"


def send_message(proc, msg, framing="ndjson"):
    body = json.dumps(msg, ensure_ascii=False).encode("utf-8")
    if framing == "content-length":
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("utf-8")
        proc.stdin.write(header + body)
    else:
        proc.stdin.write(body + b"\n")
    proc.stdin.flush()


def read_message(proc, framing="ndjson"):
    if framing == "content-length":
        content_length = 0
        while True:
            line = proc.stdout.readline()
            if not line:
                return None
            line_str = line.decode("utf-8").strip()
            if not line_str:
                break
            if line_str.lower().startswith("content-length:"):
                content_length = int(line_str.split(":", 1)[1].strip())
        if content_length == 0:
            return None
        body = proc.stdout.read(content_length)
        return json.loads(body.decode("utf-8"))
    line = proc.stdout.readline()
    if not line:
        return None
    return json.loads(line.decode("utf-8"))


def start_server(with_credentials=True):
    env = os.environ.copy()
    env.pop("TRELLO_API_KEY", None)
    env.pop("TRELLO_TOKEN", None)
    if with_credentials:
        env["TRELLO_API_KEY"] = VALID_API_KEY
        env["TRELLO_TOKEN"] = VALID_TOKEN
    return subprocess.Popen(
        [sys.executable, SERVER_PATH],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )


def stop_server(proc):
    if proc.stdin and not proc.stdin.closed:
        proc.stdin.close()
    if proc.poll() is None:
        proc.terminate()
        proc.wait(timeout=5)
    if proc.stdout and not proc.stdout.closed:
        proc.stdout.close()
    if proc.stderr and not proc.stderr.closed:
        proc.stderr.close()


def call_tool(proc, tool_id, tool_name, arguments):
    """Llama a una herramienta y devuelve la respuesta."""
    send_message(proc, {
        "jsonrpc": "2.0", "id": tool_id,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    })
    return read_message(proc)


def init_server(proc):
    """Inicializa el servidor y devuelve la respuesta."""
    send_message(proc, {
        "jsonrpc": "2.0", "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "test-e2e", "version": "1.0.0"},
        },
    })
    return read_message(proc)


class TestE2EProtocol(unittest.TestCase):
    """Protocolo MCP basico: initialize, tools/list, ping, errores."""

    def test_full_protocol_flow(self):
        proc = start_server()
        try:
            # 1. Initialize
            resp = init_server(proc)
            self.assertIsNotNone(resp)
            self.assertEqual(resp["id"], 1)
            self.assertEqual(resp["result"]["serverInfo"]["name"], "trello-client")
            self.assertEqual(resp["result"]["protocolVersion"], "2024-11-05")
            self.assertEqual(resp["result"]["serverInfo"]["version"], "3.1.0")

            # 2. Notification (no response expected)
            send_message(proc, {
                "jsonrpc": "2.0",
                "method": "notifications/initialized",
                "params": {},
            })

            # 3. Tools list: 15 herramientas
            send_message(proc, {
                "jsonrpc": "2.0", "id": 2,
                "method": "tools/list", "params": {},
            })
            resp = read_message(proc)
            self.assertEqual(resp["id"], 2)
            tools = resp["result"]["tools"]
            self.assertEqual(len(tools), 17)
            tool_names = {t["name"] for t in tools}
            expected = {
                "verify-credentials", "list-boards", "get-board",
                "get-card", "get-card-checklists", "get-sprint-status", "sync-stories",
                "create-board", "manage-lists", "manage-labels",
                "create-cards", "search-cards", "update-card", "add-checklist", "attach-file",
                "get-board-members", "invite-member",
            }
            self.assertEqual(tool_names, expected)

            # 4. Cada herramienta tiene inputSchema valido
            for t in tools:
                self.assertIn("inputSchema", t,
                              f"Falta inputSchema en {t['name']}")
                self.assertEqual(t["inputSchema"]["type"], "object",
                                 f"inputSchema no es object en {t['name']}")
                self.assertIn("properties", t["inputSchema"],
                              f"Falta properties en inputSchema de {t['name']}")
                annotations = t.get("annotations") or {}
                for hint in ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"):
                    self.assertIn(hint, annotations, f"Falta {hint} en {t['name']}")

            # 5. Ping
            send_message(proc, {
                "jsonrpc": "2.0", "id": 3,
                "method": "ping", "params": {},
            })
            resp = read_message(proc)
            self.assertEqual(resp["id"], 3)
            self.assertEqual(resp["result"], {})

            # 6. Unknown method -> error -32601
            send_message(proc, {
                "jsonrpc": "2.0", "id": 4,
                "method": "invalid/method", "params": {},
            })
            resp = read_message(proc)
            self.assertEqual(resp["id"], 4)
            self.assertIn("error", resp)
            self.assertEqual(resp["error"]["code"], -32601)

            # 7. Herramienta inexistente -> isError
            resp = call_tool(proc, 5, "herramienta-falsa", {})
            self.assertTrue(resp["result"]["isError"])
            self.assertIn("no encontrada", resp["result"]["content"][0]["text"])

        finally:
            stop_server(proc)


class TestE2EToolValidation(unittest.TestCase):
    """Cada herramienta valida sus argumentos correctamente via protocolo real."""

    def setUp(self):
        self.proc = start_server()
        init_server(self.proc)
        self._next_id = 10

    def tearDown(self):
        stop_server(self.proc)

    def _call(self, tool_name, arguments):
        self._next_id += 1
        return call_tool(self.proc, self._next_id, tool_name, arguments)

    def _assert_error(self, resp, expected_text):
        self.assertTrue(resp["result"]["isError"],
                        f"Se esperaba error en {resp}")
        self.assertIn(expected_text,
                      resp["result"]["content"][0]["text"])

    def _assert_success(self, resp):
        self.assertFalse(resp["result"].get("isError", False),
                         f"No se esperaba error: {resp['result']['content'][0]['text']}")

    # -- verify-credentials: no necesita argumentos, falla con 401 (creds falsas) --

    def test_verify_credentials_fake_creds(self):
        resp = self._call("verify-credentials", {})
        self._assert_error(resp, "invalidas")

    # -- get-board: validacion de boardId --

    def test_get_board_path_traversal(self):
        resp = self._call("get-board", {"boardId": BAD_ID})
        self._assert_error(resp, "formato valido")

    def test_get_board_empty_id(self):
        resp = self._call("get-board", {"boardId": ""})
        self._assert_error(resp, "formato valido")

    def test_get_board_short_id(self):
        resp = self._call("get-board", {"boardId": "abc123"})
        self._assert_error(resp, "formato valido")

    def test_get_card_path_traversal(self):
        resp = self._call("get-card", {"cardId": BAD_ID})
        self._assert_error(resp, "formato valido")

    # -- create-board: validacion de name --

    def test_create_board_empty_name(self):
        resp = self._call("create-board", {"name": ""})
        self._assert_error(resp, "obligatorio")

    def test_create_board_whitespace_name(self):
        resp = self._call("create-board", {"name": "   "})
        self._assert_error(resp, "obligatorio")

    def test_update_card_without_fields(self):
        resp = self._call("update-card", {"cardId": VALID_TRELLO_ID})
        self._assert_error(resp, "al menos un campo")

    # -- manage-lists: validacion de action y boardId --

    def test_manage_lists_invalid_action(self):
        resp = self._call("manage-lists", {
            "boardId": VALID_TRELLO_ID, "action": "destroy",
        })
        self._assert_error(resp, "no reconocida")

    def test_manage_lists_bad_board_id(self):
        resp = self._call("manage-lists", {
            "boardId": "INVALID", "action": "create", "name": "Test",
        })
        self._assert_error(resp, "formato valido")

    def test_manage_lists_create_no_name(self):
        resp = self._call("manage-lists", {
            "boardId": VALID_TRELLO_ID, "action": "create", "name": "",
        })
        self._assert_error(resp, "obligatorio")

    def test_manage_lists_reorder_no_pos(self):
        resp = self._call("manage-lists", {
            "boardId": VALID_TRELLO_ID, "action": "reorder",
            "listId": VALID_TRELLO_ID,
        })
        self._assert_error(resp, "obligatorio")

    def test_manage_lists_rename_no_name(self):
        resp = self._call("manage-lists", {
            "boardId": VALID_TRELLO_ID, "action": "rename",
            "listId": VALID_TRELLO_ID, "name": "",
        })
        self._assert_error(resp, "obligatorio")

    # -- manage-labels: validacion --

    def test_manage_labels_invalid_action(self):
        resp = self._call("manage-labels", {
            "boardId": VALID_TRELLO_ID, "action": "explode",
        })
        self._assert_error(resp, "no reconocida")

    def test_manage_labels_create_no_name(self):
        resp = self._call("manage-labels", {
            "boardId": VALID_TRELLO_ID, "action": "create", "name": "",
        })
        self._assert_error(resp, "obligatorio")

    def test_manage_labels_rename_accepts_label_id(self):
        resp = self._call("manage-labels", {
            "boardId": VALID_TRELLO_ID,
            "action": "rename",
            "labelId": VALID_TRELLO_ID,
            "name": "Critica",
        })
        self.assertIn("result", resp)

    # -- create-cards: validacion --

    def test_create_cards_empty(self):
        resp = self._call("create-cards", {
            "listId": VALID_TRELLO_ID, "cards": [],
        })
        self._assert_error(resp, "necesaria")

    def test_create_cards_bad_list_id(self):
        resp = self._call("create-cards", {
            "listId": "BAD", "cards": [{"name": "T", "desc": "D"}],
        })
        self._assert_error(resp, "formato valido")

    # -- search-cards: validacion de boardId --

    def test_search_cards_bad_board_id(self):
        resp = self._call("search-cards", {"boardId": "INVALID"})
        self._assert_error(resp, "formato valido")

    # -- add-checklist: validacion --

    def test_add_checklist_bad_card_id(self):
        resp = self._call("add-checklist", {
            "cardId": "BAD", "name": "DoD", "items": ["Test"],
        })
        self._assert_error(resp, "formato valido")

    def test_add_checklist_no_name(self):
        resp = self._call("add-checklist", {
            "cardId": VALID_TRELLO_ID, "name": "", "items": ["Test"],
        })
        self._assert_error(resp, "obligatorio")

    def test_add_checklist_no_items(self):
        resp = self._call("add-checklist", {
            "cardId": VALID_TRELLO_ID, "name": "DoD", "items": [],
        })
        self._assert_error(resp, "necesario")

    # -- attach-file: validacion --

    def test_attach_file_bad_card_id(self):
        resp = self._call("attach-file", {
            "cardId": "BAD", "fileName": "test.md", "content": "algo",
        })
        self._assert_error(resp, "formato valido")

    def test_attach_file_no_filename(self):
        resp = self._call("attach-file", {
            "cardId": VALID_TRELLO_ID, "fileName": "", "content": "algo",
        })
        self._assert_error(resp, "obligatorio")

    def test_attach_file_no_content(self):
        resp = self._call("attach-file", {
            "cardId": VALID_TRELLO_ID, "fileName": "test.md", "content": "",
        })
        self._assert_error(resp, "obligatorio")

    # -- get-board-members: validacion --

    def test_get_board_members_bad_id(self):
        resp = self._call("get-board-members", {"boardId": "INVALID"})
        self._assert_error(resp, "formato valido")

    # -- invite-member: validacion robusta de email --

    def test_invite_member_bad_board_id(self):
        resp = self._call("invite-member", {
            "boardId": "BAD", "email": "a@b.com",
        })
        self._assert_error(resp, "formato valido")

    def test_invite_member_empty_email(self):
        resp = self._call("invite-member", {
            "boardId": VALID_TRELLO_ID, "email": "",
        })
        self._assert_error(resp, "formato valido")

    def test_invite_member_email_no_domain(self):
        resp = self._call("invite-member", {
            "boardId": VALID_TRELLO_ID, "email": "user@",
        })
        self._assert_error(resp, "formato valido")

    def test_invite_member_email_at_only(self):
        resp = self._call("invite-member", {
            "boardId": VALID_TRELLO_ID, "email": "@@",
        })
        self._assert_error(resp, "formato valido")

    def test_invite_member_email_no_tld(self):
        resp = self._call("invite-member", {
            "boardId": VALID_TRELLO_ID, "email": "a@b",
        })
        self._assert_error(resp, "formato valido")

    def test_invite_member_invalid_type(self):
        resp = self._call("invite-member", {
            "boardId": VALID_TRELLO_ID,
            "email": "ana@empresa.com",
            "type": "viewer",
        })
        self._assert_error(resp, "no reconocido")


class TestE2EResilience(unittest.TestCase):
    """El servidor sobrevive a mensajes malformados y no se corrompe."""

    def test_malformed_json_doesnt_crash(self):
        """JSON invalido no mata el servidor; sigue respondiendo despues."""
        proc = start_server()
        try:
            init_server(proc)

            # Enviar JSON malformado en NDJSON
            proc.stdin.write(b"{not valid json at all}\n")
            proc.stdin.flush()

            # El servidor debe seguir vivo: enviar un ping y esperar respuesta
            send_message(proc, {
                "jsonrpc": "2.0", "id": 99,
                "method": "ping", "params": {},
            })
            resp = read_message(proc)
            self.assertIsNotNone(resp, "Servidor murio tras JSON malformado")
            self.assertEqual(resp["id"], 99)

        finally:
            stop_server(proc)

    def test_utf8_multibyte_integrity(self):
        """Caracteres multibyte (tildes, ene) no corrompen Content-Length."""
        proc = start_server()
        try:
            init_server(proc)

            # Tool call con caracteres especiales
            resp = call_tool(proc, 2, "search-cards", {
                "boardId": VALID_TRELLO_ID,
                "query": "busqueda con tildes aeiou y ene",
            })
            # Falla con 401 (creds falsas), pero el protocolo no se corrompe
            self.assertIsNotNone(resp, "Protocolo corrompido con UTF-8")
            self.assertEqual(resp["id"], 2)

        finally:
            stop_server(proc)

    def test_multiple_rapid_messages(self):
        """10 pings rapidos consecutivos llegan y responden en orden."""
        proc = start_server()
        try:
            init_server(proc)

            for i in range(10, 20):
                send_message(proc, {
                    "jsonrpc": "2.0", "id": i,
                    "method": "ping", "params": {},
                })

            for i in range(10, 20):
                resp = read_message(proc)
                self.assertIsNotNone(resp, f"Respuesta {i} perdida")
                self.assertEqual(resp["id"], i)

        finally:
            stop_server(proc)

    def test_ndjson_line_has_no_embedded_newline(self):
        """Cada respuesta NDJSON es una sola linea JSON."""
        proc = start_server()
        try:
            init_server(proc)
            send_message(proc, {
                "jsonrpc": "2.0", "id": 2,
                "method": "tools/list", "params": {},
            })
            line = proc.stdout.readline()
            self.assertTrue(line.endswith(b"\n"))
            parsed = json.loads(line.decode("utf-8"))
            self.assertEqual(len(parsed["result"]["tools"]), 17)
        finally:
            stop_server(proc)

    def test_legacy_content_length_framing_still_works(self):
        proc = start_server()
        try:
            send_message(proc, {
                "jsonrpc": "2.0", "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "test-e2e", "version": "1.0.0"},
                },
            }, framing="content-length")
            resp = read_message(proc, framing="content-length")
            self.assertEqual(resp["id"], 1)
            self.assertEqual(resp["result"]["protocolVersion"], "2025-06-18")
        finally:
            stop_server(proc)

    def test_unknown_protocol_version_falls_back_to_latest(self):
        proc = start_server()
        try:
            send_message(proc, {
                "jsonrpc": "2.0", "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "1999-01-01",
                    "capabilities": {},
                    "clientInfo": {"name": "test-e2e", "version": "1.0.0"},
                },
            })
            resp = read_message(proc)
            self.assertEqual(resp["result"]["protocolVersion"], "2025-11-25")
        finally:
            stop_server(proc)


class TestE2EServerStartup(unittest.TestCase):
    """El servidor permanece vivo aunque falten credenciales."""

    def test_missing_credentials_keeps_server_alive_and_returns_is_error(self):
        proc = start_server(with_credentials=False)
        try:
            self.assertIsNone(proc.poll(), "El servidor no debe salir al arrancar sin credenciales")
            resp = init_server(proc)
            self.assertEqual(resp["id"], 1)
            tool_resp = call_tool(proc, 2, "verify-credentials", {})
            self.assertTrue(tool_resp["result"]["isError"])
            text = tool_resp["result"]["content"][0]["text"]
            self.assertIn("TRELLO_API_KEY", text)
            self.assertIn("/pspo-agent:onboarding", text)
        finally:
            stop_server(proc)

    def test_invalid_api_key_format_keeps_server_alive(self):
        env = os.environ.copy()
        env["TRELLO_API_KEY"] = "not-hex"
        env["TRELLO_TOKEN"] = VALID_TOKEN
        proc = subprocess.Popen(
            [sys.executable, SERVER_PATH],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=env,
        )
        try:
            resp = init_server(proc)
            self.assertEqual(resp["id"], 1)
            tool_resp = call_tool(proc, 2, "list-boards", {})
            self.assertTrue(tool_resp["result"]["isError"])
            self.assertIn("formato invalido", tool_resp["result"]["content"][0]["text"])
        finally:
            stop_server(proc)

    def test_invalid_token_format_keeps_server_alive(self):
        env = os.environ.copy()
        env["TRELLO_API_KEY"] = VALID_API_KEY
        env["TRELLO_TOKEN"] = "bad-token"
        proc = subprocess.Popen(
            [sys.executable, SERVER_PATH],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=env,
        )
        try:
            resp = init_server(proc)
            self.assertEqual(resp["id"], 1)
            tool_resp = call_tool(proc, 2, "list-boards", {})
            self.assertTrue(tool_resp["result"]["isError"])
            self.assertIn("formato invalido", tool_resp["result"]["content"][0]["text"])
        finally:
            stop_server(proc)


class TestE2EPluginIntegrity(unittest.TestCase):
    """Verifica que la estructura del plugin es integra y coherente."""

    def setUp(self):
        with open(os.path.join(PLUGIN_ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
            self.plugin = json.load(f)

    def test_all_skill_files_referenced_in_plugin_exist(self):
        """Autodescubrimiento: cada directorio de skills/ debe contener SKILL.md."""
        skills_dir = os.path.join(PLUGIN_ROOT, "skills")
        for skill in os.listdir(skills_dir):
            if os.path.isdir(os.path.join(skills_dir, skill)):
                self.assertTrue(
                    os.path.exists(os.path.join(skills_dir, skill, "SKILL.md")),
                    f"Falta SKILL.md en skills/{skill}")

    def test_all_agent_files_referenced_in_plugin_exist(self):
        """Autodescubrimiento: agents/ solo debe contener ficheros .md."""
        agents_dir = os.path.join(PLUGIN_ROOT, "agents")
        agents = os.listdir(agents_dir)
        self.assertTrue(agents, "agents/ no puede estar vacio")
        for agent in agents:
            self.assertTrue(agent.endswith(".md"),
                            f"Fichero inesperado en agents/: {agent}")

    def test_commands_directory_is_absent(self):
        """v3 consolida commands/ en skills/: el directorio ya no es el entrypoint."""
        commands_dir = os.path.join(PLUGIN_ROOT, "commands")
        self.assertFalse(os.path.isdir(commands_dir),
                         "commands/ no debe existir; las skills son el entrypoint canonico")

    def test_mcp_server_script_exists(self):
        with open(os.path.join(PLUGIN_ROOT, ".mcp.json"), encoding="utf-8") as f:
            mcp = json.load(f)["mcpServers"]
        command = mcp["trello-client"]["command"].replace("${CLAUDE_PLUGIN_ROOT}/", "")
        script_path = os.path.join(PLUGIN_ROOT, command)
        self.assertTrue(os.path.exists(script_path),
                        f"Script MCP no existe: {script_path}")
        self.assertTrue(os.path.exists(os.path.join(PLUGIN_ROOT, "servers", "trello-mcp-launcher.py")))

    def test_hooks_scripts_referenced_exist(self):
        import shlex

        with open(os.path.join(PLUGIN_ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            hooks = json.load(f)
        wrapper_rel = "hooks/run-hook.cmd"
        wrapper_path = os.path.join(PLUGIN_ROOT, wrapper_rel)
        self.assertTrue(os.path.exists(wrapper_path),
                        f"Falta el envoltorio poliglota: {wrapper_rel}")
        for event_hooks in hooks["hooks"].values():
            for matcher_group in event_hooks:
                for hook in matcher_group["hooks"]:
                    cmd = hook["command"]
                    # Contrato nuevo: "${CLAUDE_PLUGIN_ROOT}/hooks/run-hook.cmd" <script>
                    parts = shlex.split(cmd.replace("${CLAUDE_PLUGIN_ROOT}/", ""))
                    self.assertEqual(parts[0], wrapper_rel,
                                     f"El hook no usa el envoltorio: {cmd}")
                    self.assertGreaterEqual(len(parts), 2,
                                            f"El hook no indica script: {cmd}")
                    script = parts[1]
                    script_path = os.path.join(PLUGIN_ROOT, "hooks", "scripts", script)
                    self.assertTrue(os.path.exists(script_path),
                                    f"Hook script no existe: hooks/scripts/{script}")

    def test_versions_consistent(self):
        """La version debe ser la misma en plugin.json, config/defaults.json y marketplace.json."""
        plugin_version = self.plugin["version"]

        with open(os.path.join(PLUGIN_ROOT, "config/defaults.json"), encoding="utf-8") as f:
            settings = json.load(f)
        self.assertEqual(settings["version"], plugin_version,
                         "Version de config/defaults.json no coincide con plugin.json")

        with open(os.path.join(PLUGIN_ROOT, ".claude-plugin", "marketplace.json"), encoding="utf-8") as f:
            marketplace = json.load(f)
        mp_version = marketplace["plugins"][0]["version"]
        self.assertEqual(mp_version, plugin_version,
                         "Version de marketplace.json no coincide con plugin.json")

    def test_agent_mcp_references_valid(self):
        """mcpServers no es un campo soportado en frontmatter de agentes: ninguno debe declararlo."""
        agents_dir = os.path.join(PLUGIN_ROOT, "agents")
        for agent in os.listdir(agents_dir):
            with open(os.path.join(agents_dir, agent), encoding="utf-8") as f:
                content = f.read()
            self.assertNotIn("mcpServers:", content,
                             f"Agente {agent} declara mcpServers, campo no soportado "
                             "que se ignora silenciosamente")

    def test_publisher_restricts_tools_and_keeps_mcp_access(self):
        """El publisher declara el minimo de tools, incluyendo las MCP de Trello."""
        with open(os.path.join(PLUGIN_ROOT, "agents", "publisher.md"), encoding="utf-8") as f:
            frontmatter = f.read().split("---")[1]
        self.assertIn("tools:", frontmatter)
        self.assertIn("mcp__plugin_pspo-agent_trello-client__create-cards", frontmatter)
        self.assertIn("mcp__plugin_pspo-agent_notion-client__sync-stories", frontmatter)
        self.assertIn("mcp__plugin_pspo-agent_github-client__get-sprint-status", frontmatter)
        self.assertNotIn("Bash", frontmatter)


if __name__ == "__main__":
    unittest.main()
