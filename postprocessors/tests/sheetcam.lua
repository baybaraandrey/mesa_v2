-- Minimal SheetCam callback inputs. Concatenated with the test case by Python.
post = {
   DISABLE_ROTARY = 4, SetOptions = function() end, ForceExtension = function() end,
   Error = function(msg) io.stderr:write(msg .. "\n") end, TextDirect = io.write
}
scale, metric = 1, 1
currentX, currentY, currentZ = 0,0,0
operationClass, toolClass, tool = "JetOperation", "PlasmaTool", 1
dofile("sheetcam/mesa_v2.scpost")
OnInit()
OnNewPart()
function section(f, t)
   feedRate, tool = f,t or 1
   OnNewOperation()
   OnToolChange()
end
function rapid(x,y,z)
   endX,endY,endZ = x,y,z or currentZ
   OnRapid()
   currentX,currentY,currentZ = endX,endY,endZ
end
function power(v)
   if v == 1 then OnPenDown() else OnPenUp() end
end
function move(x,y,f,z)
   endX,endY,feedRate,endZ = x,y,f,z or currentZ
   OnMove()
   currentX,currentY,currentZ = endX,endY,endZ
end
function arc(x,y,cx,cy,sweep,f,z)
   endX,endY,arcCentreX,arcCentreY,arcAngle,feedRate,endZ = x,y,cx,cy,math.rad(sweep),f,z or currentZ
   OnArc()
   currentX,currentY,currentZ = endX,endY,endZ
end
finish = OnFinish
