from enum import Enum

PROTOCOL_VERSION: int = 2

class RemoteMessageType(Enum):
    # Connection and Protocol Messages
    protocol_version = "protocol_version"
    join = "join"
    channel_joined = "channel_joined"
    client_joined = "client_joined"
    client_left = "client_left"
    generate_key = "generate_key"
    
    # Control Messages
    key = "key"
    speak = "speak"
    cancel = "cancel"
    pause_speech = "pause_speech"
    tone = "tone"
    wave = "wave"
    send_SAS = "send_SAS"  # Send Secure Attention Sequence
    index = "index"
    
    # Display and Braille Messages
    display = "display"
    braille_input = "braille_input"
    set_braille_info = "set_braille_info"
    set_display_size = "set_display_size"
    
    # Clipboard Operations
    set_clipboard_text = "set_clipboard_text"
    
    # System Messages
    motd = "motd"
    version_mismatch = "version_mismatch"
    ping = "ping"
    pong = "pong"
    error = "error"
    nvda_not_connected = "nvda_not_connected" # This was added in version 2 but never implemented on the server
    
    # Admin Messages
    auth_admin = "auth_admin"
    auth_admin_response = "auth_admin_response"
    admin_list_channels = "admin_list_channels"
    admin_channel_list = "admin_channel_list"
    admin_approve_channel = "admin_approve_channel"
    admin_remove_channel = "admin_remove_channel"
    admin_response = "admin_response"
    # Admin-triggered immediate GitHub update check (v1.1.0/3.2.3) - see
    # server.py's do_admin_check_for_updates. Bypasses the daily due-gate,
    # unlike the server's own scheduled check.
    admin_check_for_updates = "admin_check_for_updates"    # request: no payload
    admin_update_check_response = "admin_update_check_response"  # response: {server: {...}, client: {...}}

    # Session discovery & control handoff (non-admin) - see server.py's
    # do_list_sessions/handle_control_gesture/Channel.toggle_controller.
    list_sessions = "list_sessions"        # request: who else is online & controllable
    session_list = "session_list"          # response: [{key, client_count, has_controller}]
    control_changed = "control_changed"    # broadcast to masters: {controller: <user_id or None>}
    control_denied = "control_denied"      # a non-controller master's input was not relayed

    # Self-update push (non-admin) - see server.py's send_addon_update and
    # addon_update.py. Sent unconditionally on every connection (like motd,
    # before join/authorization), so even a quarantined/outdated client can
    # be told to update itself.
    addon_update = "addon_update"          # {version: "3.2", url: "https://.../remote-3.2.nvda-addon"}

    # Server version info (v1.1.0/3.2.3) - see server.py's send_server_info/
    # do_get_server_info. Request/response, NOT sent unconditionally like
    # motd/addon_update above: an old client that doesn't recognize
    # 'server_info' would log.error on it (RemoteMessageType(...) raises
    # ValueError in transport.py's parse()), which NVDA turns into an
    # audible error.wav on every connect/reconnect. Sent by transport.py's
    # onConnected right alongside protocol_version/join, so only ever
    # received by a client new enough to have sent the request itself - not
    # admin-gated, the server's own version is not sensitive information.
    get_server_info = "get_server_info"    # request: no payload
    server_info = "server_info"            # response: {version: "1.1.0", update_check: {...} | None}

    # Consent-gated diagnostic log retrieval (admin-initiated) - see
    # server/state.py's PendingLogRequest and diagnostics.py. Admin asks the
    # server for a specific session's NVDA log; the server relays a consent
    # request to that session's slave connection and, while it's pending,
    # denies ALL master input on that channel (not just the current
    # controller) - remote key control here uses real Win32 SendInput
    # (input.py's send_key), so an ordinary modal dialog alone would not
    # stop an already-connected controller from approving its own request.
    admin_request_logs = "admin_request_logs"        # admin request: {key: <session>}
    admin_log_upload_status = "admin_log_upload_status"  # response to the admin: {key, status: denied|timeout|error|saved, detail, truncated}
    request_log_access = "request_log_access"         # server -> slave: no payload
    log_access_response = "log_access_response"       # slave -> server: {granted: bool}
    log_upload = "log_upload"                         # slave -> server: {content: str, truncated: bool}

    # Server v1.5.0. The controlled machine (slave) ends remote control by
    # every master connected to its session - "disconnect the computers
    # controlling me". Handled by the server itself, never relayed.
    revoke_control = "revoke_control"                 # slave -> server: no payload
    # server -> master, only to masters that listed it in their join's
    # 'capabilities': the controlled machine ended remote control; close
    # this connection deliberately (no auto-reconnect).
    control_revoked = "control_revoked"               # no payload
    # server -> master (same capability gating): join refused because the
    # target is already controlling this machine (mutual control would make
    # every output bounce between the two machines forever).
    mutual_control_refused = "mutual_control_refused"  # {key: <target session>}


# Sent as 'capabilities' on every join: the server->client message types
# above that this client can handle (server >= 1.5.0 only ever sends them to
# a client that listed them - see server.py's User.capabilities).
CLIENT_CAPABILITIES = ("control_revoked", "mutual_control_refused")

# First relay server version that handles revoke_control itself. Against an
# older server the message would be relayed as-is to the masters, whose
# clients don't know the type (audible error.wav) - so it's never sent there.
REVOKE_CONTROL_MIN_SERVER_VERSION = (1, 5, 0)


SERVER_PORT = 6837
URL_PREFIX = 'nvdaremote://'


