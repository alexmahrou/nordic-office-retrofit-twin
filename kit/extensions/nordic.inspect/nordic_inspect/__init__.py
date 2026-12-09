
import asyncio,json,re,os, urllib.parse
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
import carb, omni.ext, omni.ui as ui, omni.usd, omni.kit.app
from pxr import UsdGeom

class _NeverRedirect(HTTPRedirectHandler):
    def redirect_request(self,*_): return None

def get_data(variant,tag,guid):
    url='http://127.0.0.1:8103/api/element?'+urllib.parse.urlencode(dict(variant=variant,tag=tag,guid=guid))
    try:
        with build_opener(ProxyHandler({}),_NeverRedirect()).open(Request(url,headers={'Accept':'application/json'}),timeout=12) as r:
            raw=r.read(262145)
        if len(raw)>262144: return 'Autodesk reply exceeded the size limit.', False
        data=json.loads(raw)
        if not isinstance(data,dict): return 'Invalid Autodesk reply.',False
        element=data.get('element') or {}
        if (data.get('source')!='live Autodesk AEC GraphQL' or data.get('geometryIdentityVerified') is not True
            or element.get('ifcGuid')!=guid or str(element.get('nativeTag'))!=tag):
            return 'Reply did not verify this IFC selection. No record shown.',False
        return f"Exact live Autodesk record | {data.get('graphQlBytes','?')} GraphQL bytes\n"+json.dumps(data,ensure_ascii=True,indent=2)[:5500],True
    except HTTPError as e:
        try:
            msg=json.loads(e.read(8192)).get('error','No record returned')
            return f'{msg} (HTTP {e.code}).',False
        except ValueError:
            return f'No record returned (HTTP {e.code}).',False
    except (URLError,TimeoutError,OSError,ValueError):
        return 'Live Autodesk data unavailable. Local geometry remains available.',False

class NordicInspect(omni.ext.IExt):
    def on_startup(self,ext_id):
        self.ctx=omni.usd.get_context()
        self.root=Path(os.environ['NORDIC_TWIN_DIR'])
        self.current=None; self.task=None; self.catalog={}
        self.window=ui.Window('Nordic Office | Element inspection',width=520,height=640)
        with self.window.frame:
            with ui.VStack(spacing=7):
                ui.Label('Nordic Office | Model variants',height=25,style={'font_size':19})
                with ui.HStack(height=30,spacing=8):
                    ui.Button('Concrete design',clicked_fn=lambda:self.open('concrete'))
                    ui.Button('Timber design',clicked_fn=lambda:self.open('timber'))
                self.heading=ui.Label('Loading local geometry...',height=25)
                self.selection=ui.Label('Select a single element in the 3D view or Stage tree.',word_wrap=True,height=49)
                self.comparison=ui.Label('',word_wrap=True,height=44)
                self.outcome=ui.Label('',word_wrap=True,height=29)
                with ui.HStack(height=25,spacing=8):
                    ui.Button('Select example exterior wall',clicked_fn=self.sample)
                    ui.Button('Retry selection',clicked_fn=self.retry)
                with ui.ScrollingFrame(height=410):
                    self.details=ui.Label('',word_wrap=True)
        self.sub=self.ctx.get_stage_event_stream().create_subscription_to_pop(self.event,name='Nordic USD selection')
        self.open('concrete')
        self.dock_task=asyncio.ensure_future(self._dock())

    async def _dock(self):
        for _ in range(180):
            other=ui.Workspace.get_window('Property')
            if other is not None and other.docked:
                h=ui.Workspace.get_window(self.window.title)
                if h is not None:
                    h.dock_in(other,ui.DockPosition.SAME)
                    h.focus()
                    return
            await omni.kit.app.get_app().next_update_async()

    def open(self,variant):
        asyncio.ensure_future(self._open(variant))

    async def _open(self,variant):
        self.heading.text='Opening '+variant+' design...'
        path=self.root/'geometry'/('Nordic-'+variant.title()+'.usdc')
        if variant=='concrete' and not path.with_suffix('.json').is_file():
            path=self.root/'geometry'/'Nordic-Concrete-Pilot.usdc'
        if not path.is_file() or not path.with_suffix('.json').is_file():
            self.heading.text='Local '+variant+' conversion is not available.'
            return
        ok,msg=await self.ctx.open_stage_async(str(path))
        if not ok:
            self.heading.text='Kit could not open '+variant+' design.'
            carb.log_error('NORDIC_KIT_STAGE_FAILED '+str(msg))
            return
        stage=self.ctx.get_stage()
        frame=UsdGeom.BBoxCache(0,['default','render','proxy']).ComputeWorldBound(stage.GetDefaultPrim()).ComputeAlignedRange()
        camera=stage.GetPrimAtPath('/DemoCamera')
        if camera:
            try:
                from omni.kit.viewport.utility import get_active_viewport
                get_active_viewport().camera_path='/DemoCamera'
            except (ImportError,AttributeError):
                pass
        summary=json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))['summary']
        label='one source wall (pilot)' if summary.get('pilot') else f"{summary['elements']:,} local USD meshes"
        self.heading.text=variant.title()+' design | '+label
        carb.log_warn('NORDIC_KIT_STAGE_READY '+variant+' bounds='+str(frame))

    def sample(self):
        stage=self.ctx.get_stage()
        if not stage:return
        var=stage.GetDefaultPrim().GetAttribute('nordic:variant').Get()
        if var in ('concrete','timber'):
            guid='1XZhZUj4L1L8iVitqfIGhG'
            p=stage.GetPrimAtPath('/NordicOffice/IfcWall/g_'+guid.encode('ascii').hex())
            if p and p.IsValid():
                self.ctx.get_selection().set_selected_prim_paths([str(p.GetPath())],False)
                return
        for p in stage.Traverse():
            if p.GetAttribute('nordic:ifcClass') and p.GetAttribute('nordic:ifcClass').Get()=='IfcWall':
                self.ctx.get_selection().set_selected_prim_paths([str(p.GetPath())],False)
                return

    def event(self,event):
        if event.type in (int(omni.usd.StageEventType.SELECTION_CHANGED),int(omni.usd.StageEventType.OPENED),int(omni.usd.StageEventType.CLOSED)):
            self.update()

    def retry(self):
        self.current=None
        self.update()

    def update(self):
        stage=self.ctx.get_stage()
        paths=self.ctx.get_selection().get_selected_prim_paths()
        match=None
        if stage and len(paths)==1:
            prim=stage.GetPrimAtPath(paths[0])
            while prim and prim.IsValid() and not prim.IsPseudoRoot():
                def val(k):
                    a=prim.GetAttribute('nordic:'+k)
                    return a.Get() if a else None
                guid=val('ifcGuid')
                if guid:
                    match=tuple(val(x) or '' for x in ('variant','tag','ifcGuid','name','storey'))
                    break
                prim=prim.GetParent()
        if match==self.current:return
        self.current=match
        if self.task:self.task.cancel();self.task=None
        self.details.text=''
        self.outcome.text=''
        self.comparison.text=''
        if not match:
            self.selection.text='Select one element with a publisher IFC identity.'
            return
        variant,tag,guid,name,storey=match
        self.selection.text=f'{name} | {storey or "Storey not exported"}\nIFC {guid} | Source tag {tag or "not exported"}'
        self.comparison.text=self.compare(guid,tag)
        if not re.fullmatch(r'[1-9][0-9]{0,13}',tag):
            self.details.text='No numeric source tag for an exact live lookup.'
            return
        self.outcome.text='Querying the selected record...'
        self.task=asyncio.ensure_future(self.fetch(match))

    def compare(self,guid,tag):
        objects=[]
        for name in ('Concrete','Timber'):
            if name not in self.catalog:
                try:
                    d=json.loads((self.root/'geometry'/('Nordic-'+name+'.json')).read_text(encoding='utf-8'))
                    self.catalog[name]=d['elements'],d['summary'].get('sourceQuantityUnitsToSI',{})
                except (OSError,ValueError,KeyError):
                    return 'Comparison loads when both geometry conversions finish.'
            entries,units=self.catalog[name]
            e=entries.get(guid)
            if not e or e.get('tag')!=tag:
                return 'No exact same IFC GUID and tag in both local designs.'
            a=e.get('baseQuantities',{}).get('NetSideArea')
            factor=units.get('AREAUNIT')
            if not isinstance(a,(int,float)) or not isinstance(factor,(int,float)):
                return 'No comparable IFC net side area was published for this object.'
            objects.append(a*factor)
        concrete,timber=objects
        return f'IFC net wall area: concrete {concrete:,.2f} m2; timber {timber:,.2f} m2; change {timber-concrete:+,.2f} m2.'
    async def fetch(self,match):
        report,exact=await asyncio.to_thread(get_data,*match[:3])
        if self.current==match:
            line,_,body=report.partition('\n')
            self.outcome.text=line
            self.details.text=body
            carb.log_warn(f'NORDIC_KIT_SELECTION {match[0]} {match[1]} {match[2]} '+('exact' if exact else 'unlinked'))

    def on_shutdown(self):
        self.sub=None
        if self.task:self.task.cancel()
        if self.dock_task:self.dock_task.cancel()
        self.window.destroy()
