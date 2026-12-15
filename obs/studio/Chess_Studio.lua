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
  local path = script_path():gsub("\\", "/"):gsub("/+$", "") .. "/../../../Start_Studio.py"
  -- OBS can omit the hidden mode when a script is re-added manually.
  if not flags[mode] then
    obs.script_log(obs.LOG_WARNING, "Unknown camera mode. Select the new Studio collection.")
    return false
  end
  if not path:match("^%a:/") or path:find('[%%!"^&|<>%c]') then
    obs.script_log(obs.LOG_WARNING, "Cannot launch from this path: "..path..". Run py -3.12 Start_Studio.py manually.")
    return false
  end
  local file = io.open(path, "rb")
  if not file then
    obs.script_log(obs.LOG_WARNING, "Cannot find Start_Studio.py. Check the extracted folder.")
    return false
  end
  file:close()
  local result = os.execute('start "" /min py -3.12 "' .. path:gsub("/", "\\") .. '" --from-obs' .. flags[mode])
  if result~=0 and result~=true then
    obs.script_log(obs.LOG_WARNING,"Windows could not start Python. Run py -3.12 Start_Studio.py manually.")
  end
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

-- Aitum stores transforms per scene. Leave the shared window source alone.
local sites = {
  {key="lichess", label="Lichess", scene="10 | Shorts - Lichess + Eval Bar + Facecam",
   source="LIVE | LICHESS — SELECT DEDICATED BRAVE WINDOW (VIDEO + AUDIO)",
   left=570, top=146, size=736, margin=32},
  {key="chesscom", label="Chess.com", scene="11 | Shorts - Chess.com Play + Facecam",
   source="LIVE | CHESS.COM — DEDICATED BRAVE WINDOW (select once)",
   left=366, top=147, size=784, margin=0}
}
local values = {}
local function apply_crop(site)
  local src = obs.obs_get_source_by_name(site.scene)
  local scene = src and obs.obs_scene_from_source(src)
  local item = scene and obs.obs_scene_find_source(scene, site.source)
  local window = item and obs.obs_sceneitem_get_source(item)
  local w = window and obs.obs_source_get_width(window) or 0
  local h = window and obs.obs_source_get_height(window) or 0
  local v = values[site.key]
  if v and v.left >= v.margin and v.size > 0 and v.left+v.size <= w and v.top+v.size <= h then
    local crop=obs.obs_sceneitem_crop()
    crop.left=v.left-v.margin
    crop.top=v.top
    crop.right=w-v.left-v.size
    crop.bottom=h-v.top-v.size
    obs.obs_sceneitem_set_crop(item,crop)
  else
    obs.script_log(obs.LOG_WARNING, site.label..": show the vertical scene, select its window and check crop dimensions.")
  end
  if src then obs.obs_source_release(src) end
  return false
end

function script_defaults(s)
  for _,site in ipairs(sites) do
    for _,k in ipairs({"left","top","size","margin"}) do
      obs.obs_data_set_default_int(s,site.key.."_"..k,site[k])
    end
  end
end

local function crop_controls(p,site)
  local function slider(k,label,min,max)
    obs.obs_properties_add_int_slider(p,site.key.."_"..k,site.label.." "..label.." (px)",min,max,1)
  end
  slider("left","board left",0,7680)
  slider("top","board top",0,4320)
  slider("size","board size",32,4320)
  if site.margin > 0 then slider("margin","extra width for eval bar",0,180) end
  obs.obs_properties_add_button(p,site.key.."_apply","Apply "..site.label.." vertical crop",function()
    return apply_crop(site)
  end)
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
  for _,site in ipairs(sites) do crop_controls(p,site) end
  return p
end
function script_update(s)
  for _,site in ipairs(sites) do
    local v = {}
    for _,k in ipairs({"left","top","size","margin"}) do
      v[k]=obs.obs_data_get_int(s,site.key.."_"..k)
    end
    values[site.key]=v
  end
  mode = obs.obs_data_get_string(s, "mode")
  if not mode or mode=="" then
    mode="browser"
    for _,entry in ipairs({{"LIVE | FACECAM — Standard Camera (select device once)","normal"},
                           {"LIVE | FACECAM — Chess Potter Native Camera","native"}}) do
      local src=obs.obs_get_source_by_name(entry[1])
      if src then mode=entry[2]; obs.obs_source_release(src); break end
    end
  end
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
