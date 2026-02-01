local utils = require 'mp.utils'
local script_path = utils.join_path(mp.get_script_directory(), "get_info.py")
local new_ipc_server = "/tmp/mpvsocket"
local custom_python_cmd
local running = false
local script_run

if package.config:sub(1,1) == '/' then
    python_cmd = "python3"
    bin_path = utils.join_path(mp.get_script_directory(), "bin/get_info.bin")
    default_venv_bin = mp.command_native({"expand-path", "~~/.mpv_venv/bin/python"})
  else
    python_cmd = "py"
    bin_path = utils.join_path(mp.get_script_directory(), "bin/get_info.exe")
    default_venv_bin = mp.command_native({"expand-path", "~~/.mpv_venv/Scripts/python.exe"})
  end
  
  if utils.file_info(bin_path) == nil then
    bin_path = nil
  end
  
  if utils.file_info(default_venv_bin) ~= nil then
    python_cmd = default_venv_bin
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

    local arguments

    if bin_path then
      arguments = {
        bin_path,
      }
    else
      arguments = {
        python_cmd,
        script_path,
      }
    end

    table.insert(arguments, "--socket")
    table.insert(arguments, new_ipc_server)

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
        running = false
    end
    )
end

mp.add_key_binding("Ctrl+F6", "cast_info_full", function()
    if running then
      mp.abort_async_command(script_run)
    end
    running = true
    print_show_info()

end, {repeatable=false})

mp.add_key_binding("Ctrl+F7", "cast_info_native", function()  
    if running then
      mp.abort_async_command(script_run)
    end
    running = true 
    print_show_info(true)

end, {repeatable=false})