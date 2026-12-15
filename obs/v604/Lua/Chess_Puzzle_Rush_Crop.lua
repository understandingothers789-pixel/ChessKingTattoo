-- Chess Potter V5.89 | Reconstructed Puzzle Rush crop controller
-- Uses the exact two V5.86 sources and existing Crop/Pad filters.
local obs = obslua
local board = "V5.86 | PUZZLE RUSH BOARD - same window"
local strip = "V5.86 | PUZZLE RUSH INFO STRIP - same window"
local defaults = {board_left=312,board_top=101,board_width=866,board_height=866,left=1210,top=280,width=497,height=315}
local settings_ref=nil
local function crop(name,filter_name,x,y,w,h)
  local src=obs.obs_get_source_by_name(name)
  if not src then return false end
  local filter=obs.obs_source_get_filter_by_name(src,filter_name)
  if not filter then obs.obs_source_release(src);return false end
  local st=obs.obs_source_get_settings(filter)
  obs.obs_data_set_bool(st,"relative",false)
  obs.obs_data_set_int(st,"left",math.max(0,x));obs.obs_data_set_int(st,"top",math.max(0,y))
  obs.obs_data_set_int(st,"cx",math.max(1,w));obs.obs_data_set_int(st,"cy",math.max(1,h))
  obs.obs_source_update(filter,st);obs.obs_source_set_enabled(filter,true)
  obs.obs_data_release(st);obs.obs_source_release(filter);obs.obs_source_release(src)
  return true
end
local function apply(s)
  local function n(k) return obs.obs_data_get_int(s,k) end
  local a=crop(board,"V5.86 | Puzzle Rush board crop",n("board_left"),n("board_top"),n("board_width"),n("board_height"))
  local b=crop(strip,"V5.86 | Puzzle Rush info strip crop",n("left"),n("top"),n("width"),n("height"))
  return a and b
end
local function sync_window()
  local a=obs.obs_get_source_by_name(board);local b=obs.obs_get_source_by_name(strip)
  if a and b then
    local sa=obs.obs_source_get_settings(a);local sb=obs.obs_source_get_settings(b)
    local win=obs.obs_data_get_string(sa,"window")
    if win and win~="" then obs.obs_data_set_string(sb,"window",win);obs.obs_source_update(b,sb)
      obs.script_log(obs.LOG_INFO,"Puzzle Rush info strip now uses the board window.")
    else obs.script_log(obs.LOG_WARNING,"Select the Puzzle Rush board window first.") end
    obs.obs_data_release(sa);obs.obs_data_release(sb)
  else obs.script_log(obs.LOG_WARNING,"Puzzle Rush sources not found in this collection.") end
  if a then obs.obs_source_release(a) end;if b then obs.obs_source_release(b) end
end
function script_description()
  return "<h3>Chess Potter | Puzzle Rush crop</h3><p>Independent live pixel sliders for the board and the information strip. Set the board capture window first, then synchronize the strip. Applies to both stacked and side-by-side scenes.</p>"
end
function script_defaults(s) for k,v in pairs(defaults) do obs.obs_data_set_default_int(s,k,v) end end
function script_properties()
  local p=obs.obs_properties_create()
  for _,v in ipairs({{"board_left","Board left",0},{"board_top","Board top",0},{"board_width","Board width",1},{"board_height","Board height",1},{"left","Info strip left",0},{"top","Info strip top",0},{"width","Info strip width",1},{"height","Info strip height",1}}) do
    obs.obs_properties_add_int_slider(p,v[1],v[2].." (px)",v[3],3840,1)
  end
  obs.obs_properties_add_button(p,"sync","Use board window for info strip",function() sync_window();return false end)
  obs.obs_properties_add_button(p,"apply","Reapply both crop filters",function() if settings_ref then if not apply(settings_ref) then obs.script_log(obs.LOG_WARNING,"One or both crop filters were not found.") end end;return false end)
  obs.obs_properties_add_button(p,"reset","Reset to V5.86 crop values",function() if settings_ref then for k,v in pairs(defaults) do obs.obs_data_set_int(settings_ref,k,v) end;apply(settings_ref) end;return true end)
  return p
end
function script_update(s)
  if settings_ref~=s then if settings_ref then obs.obs_data_release(settings_ref) end;obs.obs_data_addref(s);settings_ref=s end
  apply(s)
end
function script_load(s) script_update(s);obs.script_log(obs.LOG_INFO,"Puzzle Rush crop controller loaded.") end
function script_unload() if settings_ref then obs.obs_data_release(settings_ref);settings_ref=nil end end
