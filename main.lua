local utils = require 'mp.utils'
local script_path = utils.join_path(mp.get_script_directory(), "get_info.py")
local custom_python_cmd = ""
local visible = false
local script_run

if package.config:sub(1,1) == '/' then
    python_cmd = "python3"
    new_ipc_server = "/tmp/mpvsocket"
else
    python_cmd = "py"
    new_ipc_server = "\\\\.\\pipe\\tmp\\mpvsocket"
end

if custom_python_cmd then
    python_cmd = custom_python_cmd
end

local function print_show_info(native)  
    native = native or false
    local path = mp.get_property("path", "")
    local dir, filename = utils.split_path(path)

    local old_ipc_server = mp.get_property_native("input-ipc-server")
    if old_ipc_server == "" then
        mp.set_property("input-ipc-server", new_ipc_server)
    else
        new_ipc_server = old_ipc_server
    end

    visible = true

    local arguments = {
        python_cmd,
        script_path,
        "--socket",
        new_ipc_server,
    }

    if native then 
        table.insert(arguments, "-n")
    end

    script_run = mp.command_native_async({
        name = "subprocess",
        playback_only = true,
        capture_stdout = false,
        args = arguments,
    },
    function(res, val, err)
        mp.set_property("input-ipc-server", old_ipc_server)
        visible = false
    end
    )
end

mp.add_key_binding("Ctrl+F6", "cast_info_full", function()   
    if not visible then
        print_show_info()
    end
end, {repeatable=true})

mp.add_key_binding("Ctrl+F7", "cast_info_native", function()   
    if not visible then    
        print_show_info(true)
    end
end, {repeatable=true})