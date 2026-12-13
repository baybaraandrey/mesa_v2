// Minimal CAM API events. The harness updates position AFTER motion callbacks.
var FEED_PER_MINUTE=1, feedMode=1, setupId=1;
var CAPABILITY_JET=2, MM=1, unit=MM, TYPE_JET=3, TOOL_PLASMA_CUTTER=4, JET_MODE_THROUGH=5;
var PLANE_XY=6, RADIUS_COMPENSATION_OFF=0, radiusCompensation=0, configured=0;
var COMMAND_POWER_ON=1, COMMAND_POWER_OFF=2, COMMAND_LOCK_MULTI_AXIS=3, COMMAND_UNLOCK_MULTI_AXIS=4, COMMAND_END=5;
function setCodePage() {}
function spatial(v) { return v; }
function toRad(v) { return Math.PI*v/180; }
function error(s) { throw new Error(s); }
function writeln(s) { print(s); }
function getProperty() { return configured; }
function Vector(x,y,z) { this.x=x; this.y=y; this.z=z; }
function isSameDirection(a,b) { return a.z == b.z; }
function setRotation() {}
function getFramePosition(p) { return p; }
var initial=new Vector(10,10,0), pos=new Vector(0,0,0), plane=PLANE_XY, full=false, multi=false, helical=false, started=false;
var tool={type:TOOL_PLASMA_CUTTER,number:1,diameter:1};
var currentSection={
  jetMode:JET_MODE_THROUGH, workOffset:1, workPlane:{forward:new Vector(0,0,1)},
  getFeedMode:function(){return feedMode;}, getJobId:function(){return setupId;},
  getParameter:function(name,fallback){return this.feed === undefined ? fallback : this.feed;},
  getType:function(){return TYPE_JET;}, isMultiAxis:function(){return multi;},
  getInitialPosition:function(){return initial;}
};
function getCurrentPosition(){return pos;}
function isFullCircle(){return full;}
function getCircularPlane(){return plane;}
function isHelical(){return helical;}
function section(f,t,x,y){
  if(x!==undefined){initial=new Vector(x,y,0);}
  if(started){onSectionEnd();}
  started=true;
  tool.number=t || 1;
  currentSection.feed=f;
  onSection();
  pos=initial;
}
function rapid(x,y,z){
  var p=new Vector(x,y,z===undefined?pos.z:z);
  onRapid(x,y,p.z);
  pos=p;
}
function power(v){onPower(v===1);}
function move(x,y,f,z){
  var p=new Vector(x,y,z===undefined?pos.z:z);
  onLinear(x,y,p.z,f);
  pos=p;
}
function arc(x,y,cx,cy,sweep,f,z){
  full=Math.abs(sweep)==360;
  var p=new Vector(x,y,z===undefined?pos.z:z);
  onCircular(sweep>0,cx,cy,pos.z,x,y,p.z,f);
  pos=p;
}
function finish(){onSectionEnd();onClose();}
