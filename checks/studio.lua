-- Run from repo root with Lua. Simulate OBS properties, timers and Windows shell.
local files, commands, clicks, buttons = {}, {}, {}, {}
local timer
local path = "C:/Downloads/Chess Studio/Files/OBS/Lua/"
function script_path() return path end
obslua = {
  obs_data_get_string=function(s,k) return s[k] end,
  obs_data_get_bool=function(s,k) return s[k] end,
  timer_add=function(fn) timer=fn end,
  timer_remove=function(fn) assert(timer==fn); timer=nil end,
  obs_get_source_by_name=function(name) return name end,
  obs_source_properties=function(src) return src end,
  obs_properties_get=function(src,k) assert(k=="refreshnocache"); return src end,
  obs_property_button_clicked=function(button,src) assert(button==src); table.insert(clicks,src) end,
  obs_properties_destroy=function() end, obs_source_release=function() end,
  obs_properties_create=function() return {} end, obs_properties_add_bool=function() end,
  obs_properties_add_button=function(_,key,_,callback) buttons[key]=callback end,
  script_log=function() end
}
dofile("obs/studio/Chess_Studio.lua")
package.config="\\"
io.open=function(name)
  local value=files[name]
  if value then return {read=function() return value end,close=function() end} end
end
os.execute=function(cmd) table.insert(commands,cmd) end
files[path.."../../../Start_Studio.py"]=true
script_properties()
script_load({mode="browser",auto=false})
timer()
assert(#commands==0)
buttons.start()
assert(#commands==1 and commands[1]:match('Start_Studio.py" %-%-from%-obs$'))
files[path.."board.ready"]="a"
timer();timer()
assert(#clicks==1)
files[path.."camera.ready"]="b"
timer();timer()
assert(#clicks==2)
files[path.."board.ready"]="c"
timer()
assert(#clicks==3)
buttons.refresh()
assert(#clicks==5)
script_unload()
script_load({mode="normal",auto=true})
timer();timer()
assert(#commands==2 and commands[2]:match("%-%-normal$"))
script_unload()
script_load({mode="native",auto=true})
timer();timer()
assert(#commands==3 and commands[3]:match("%-%-native$"))
script_unload()
print("Studio startup and reconnect checks passed")
