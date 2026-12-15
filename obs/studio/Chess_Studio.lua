-- Optional Windows startup and browser source recovery for this collection.
local obs = obslua
local board = "LIVE | OBS CHESS BOARD"
local camera = "LIVE | FACECAM — ChessKingTattoo Browser Feed"
local mode, auto, pending = "browser", false, false
local seen = {}
local function refresh(name)
  local src = obs.obs_get_source_by_name(name)
  if not src then return false end
  local props = obs.obs_source_properties(src)
  local button = props and obs.obs_properties_get(props, "refreshnocache")
  if button then obs.obs_property_button_clicked(button, src) end
  if props then obs.obs_properties_destroy(props) end
  obs.obs_source_release(src)
  return button ~= nil
end

local function start()
  local flags = {browser="", native=" --native", normal=" --normal"}
  local path = script_path() .. "../../../Start_Studio.py"
  -- Never interpolate settings into the shell. Only accept a local drive path.
  if package.config:sub(1,1) ~= "\\" or not flags[mode] or
     not path:match("^%a:[/\\]") or path:find('[%%!"^&|<>%c]') then
    obs.script_log(obs.LOG_WARNING, "Start Studio manually. Use a simple Windows folder path for automatic startup.")
    return false
  end
  local file = io.open(path, "rb")
  if not file then
    obs.script_log(obs.LOG_WARNING, "Cannot find Start_Studio.py. Check the extracted folder.")
    return false
  end
  file:close()
  os.execute('start "" /min py -3.12 "' .. path:gsub("/", "\\") .. '" --from-obs' .. flags[mode])
  return false
end

local function check(name, file)
  local f = io.open(script_path() .. file, "r")
  if not f then seen[name] = nil; return end
  local id = f:read("*l")
  f:close()
  if id and seen[name] ~= id and refresh(name) then seen[name] = id end
end

local function tick()
  if pending then
    pending = false
    if auto then start() end
  end
  check(board, "board.ready")
  if mode == "browser" then check(camera, "camera.ready") end
end

function script_description()
  return "Start the bundled Studio launcher when this collection loads. Close Studio separately to stop camera sharing."
end
function script_properties()
  local p = obs.obs_properties_create()
  obs.obs_properties_add_bool(p, "auto", "Start Studio automatically with this collection (Windows)")
  obs.obs_properties_add_button(p, "start", "Start Studio now", start)
  obs.obs_properties_add_button(p, "refresh", "Reconnect board and browser camera", function()
    refresh(board)
    if mode == "browser" then refresh(camera) end
    return false
  end)
  return p
end
function script_update(s)
  mode = obs.obs_data_get_string(s, "mode")
  auto = obs.obs_data_get_bool(s, "auto")
end
function script_load(s)
  script_update(s)
  pending = auto
  obs.timer_add(tick, 1000)
end
function script_unload()
  obs.timer_remove(tick)
end
