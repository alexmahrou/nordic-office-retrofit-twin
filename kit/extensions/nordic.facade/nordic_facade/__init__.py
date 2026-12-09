
import asyncio, csv, json, math, os, re, sys
from pathlib import Path
import carb, omni.ext, omni.ui as ui, omni.usd
from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, Vt
from nordic_inspect import get_data

def quad(x,y,z):
    return (x,y,z)

instance=None
class FacadeLab(omni.ext.IExt):
    def on_startup(self,ext_id):
        global instance
        instance=self
        self.root=Path(os.environ['NORDIC_TWIN_DIR'])
        p=str(self.root/'facade')
        if p not in sys.path:sys.path.insert(0,p)
        from optimize_building import solve
        self.solve=solve
        self.data=json.loads((self.root/'facade'/'building-catalog.json').read_text(encoding='utf-8'))
        self.ctx=omni.usd.get_context()
        self.by_path={x['p']:x for x in self.data['windows']}
        self.by_tag={x['tag']:x for x in self.data['windows']}
        self.example=self.by_tag['2505636']
        self.anchor=self.example
        self.result_stage=None
        self.generation=None
        self.model_mb=(self.root/'geometry'/'Nordic-Concrete.usdc').stat().st_size/1e6
        self.result=None
        self.live_task=None
        self.view_on=True
        self.preview_hour=15
        self.scope="All"
        self.pending=False
        self.window=ui.Window('Facade design lab',width=580,height=670)
        with self.window.frame:
            with ui.VStack(spacing=8):
                ui.Label('Nordic Office / Exterior retrofits',height=28,style={'font_size':20})
                ui.Label(f"{len(self.by_tag)} hosted exterior windows | Levels 01–04 | Concrete reference design",height=23,style={'color':0xffbcbcc6})
                with ui.HStack(height=27,spacing=6):
                    ui.Button('Frame facade',clicked_fn=self.frame)
                    ui.Button('Pick sample window',clicked_fn=self.pick)
                    ui.Button('Verify selected window',clicked_fn=self.verify)
                self.anchor_line=ui.Label('',height=23)
                self.identity=ui.Label('Live lookup is separate from design scoring.',word_wrap=True,height=48)
                with ui.HStack(height=26,spacing=7):
                    ui.Label('Facade scope',width=118)
                    for n in ('All','SE','SW','NW','NE'):ui.Button(n,clicked_fn=lambda n=n:self.set_scope(n))
                with ui.HStack(height=24):
                    ui.Label('Panel material budget (m2)',width=225)
                    self.budget=ui.FloatSlider(min=0,max=320,step=1).model
                    self.budget.set_value(80.)
                with ui.HStack(height=24):
                    ui.Label('Max winter sun loss (%)',width=225)
                    self.winter=ui.FloatSlider(min=0,max=60,step=1).model
                    self.winter.set_value(20.)
                with ui.HStack(height=29,spacing=7):
                    ui.Button('Generate design',clicked_fn=self.generate,style={'background_color':0xff3e6651})
                    ui.Button('Show baseline',clicked_fn=lambda:self.show(False))
                    ui.Button('Show proposal',clicked_fn=lambda:self.show(True))
                with ui.HStack(height=25,spacing=7):
                    ui.Label('June 21 sun preview:',width=172)
                    for h in (12,15,18):ui.Button(f'{h}:00 UTC',clicked_fn=lambda h=h:self.set_hour(h))
                self.summary=ui.Label('Generate a proposal to compare 2023 and 2024.',word_wrap=True,height=85)
                with ui.ScrollingFrame(height=180):
                    self.rows=ui.Label('',word_wrap=True,alignment=ui.Alignment.LEFT_TOP)
                with ui.HStack(height=26,spacing=7):
                    ui.Button('Save window schedule CSV',clicked_fn=self.save_csv)
                    ui.Button('Save OpenUSD proposal',clicked_fn=self.save_usd)
                self.info=ui.Label('Plane of window opening. No HVAC, diffuse light or installed-cost estimate.',word_wrap=True,height=44)
        self.sub=self.ctx.get_stage_event_stream().create_subscription_to_pop(self.event,name='Facade design selection')
        self.anchor_message()
        self.start=asyncio.ensure_future(self._dock())
    async def _dock(self):
        import omni.kit.app
        for _ in range(150):
            other=ui.Workspace.get_window('Nordic Office | Element inspection')
            if other is not None and other.docked:
                own=ui.Workspace.get_window(self.window.title)
                if own is not None:
                    own.dock_in(other,ui.DockPosition.SAME);own.focus()
                    return
            await omni.kit.app.get_app().next_update_async()
    def stage(self):
        s=self.ctx.get_stage()
        if not s:return None
        p=s.GetDefaultPrim()
        q=p.GetAttribute('nordic:variant') if p else None
        return s if q and q.Get()=='concrete' else None
    def event(self,e):
        if e.type==int(omni.usd.StageEventType.SELECTION_CHANGED):
            s=self.stage()
            if not s:return
            paths=self.ctx.get_selection().get_selected_prim_paths()
            if len(paths)!=1:return
            path=paths[0]
            w=self.by_path.get(path)
            if w is None and path.startswith('/FacadeProposal/'):
                prim=s.GetPrimAtPath(path)
                a=prim.GetAttribute('facade:sourceRevitTag') if prim else None
                w=self.by_tag.get(a.Get()) if a else None
            if w is not None and w is not self.anchor:
                self.anchor=w
                self.anchor_message()
                self.identity.text='Click Verify selected window for its live Revit record.'
    def scoped(self):
        return [w for w in self.data['windows'] if self.scope=='All' or w['aspect']==self.scope]
    def anchor_message(self):
        a=self.anchor
        self.anchor_line.text=f"Revit #{a['tag']}  |  {a['level']} / {a['aspect']}  |  Scope: {self.scope} ({len(self.scoped())})"
    def set_scope(self,n):
        self.scope=n
        self.anchor_message()
        self.info.text='Scope changed. Generate again to apply it.'
        self.frame()
    def pick(self):
        if not self.stage():
            self.info.text='Open Concrete design in the Element inspection tab.'
            return
        self.anchor=self.example
        self.anchor_message()
        self.identity.text='Click Verify selected window for its live record.'
        self.ctx.get_selection().set_selected_prim_paths([self.anchor['p']],False)
    def verify(self):
        if not self.stage():
            self.identity.text='Open Concrete design before querying.'
            return
        if self.live_task:self.live_task.cancel()
        self.identity.text='Looking up one exact Revit record...'
        self.live_task=asyncio.ensure_future(self._verify(self.anchor))
    async def _verify(self,w):
        report,ok=await asyncio.to_thread(get_data,'concrete',w['tag'],w['guid'])
        if self.anchor is not w:return
        header,_,payload=report.partition('\n')
        if ok:
            e=json.loads(payload)
            item=e['element']
            mark=item.get('properties',{}).get('Mark',{}).get('value') or 'not set'
            self.identity.text=header+f"\n{item['name']}  |  Mark {mark}  |  revision {e['revision']}"
        else:self.identity.text=header
        carb.log_warn('FACADE_LIVE '+w['tag']+' '+header)
    def frame(self):
        s=self.stage()
        if not s:
            self.info.text='Open Concrete design in the Element inspection tab.';return
        a=self.scoped()
        if not a:return
        centre=Gf.Vec3d(*((max(w['orig'][i] for w in a)+min(w['orig'][i] for w in a))/2 for i in range(3)))+Gf.Vec3d(0,0,1.25)
        n=Gf.Vec3d(*a[0]['n'],0);u=Gf.Vec3d(*a[0]['u'],0)
        if self.scope=='All':
            eye=centre+Gf.Vec3d(37,-63,26)
        else:
            extent=max(23.,max((Gf.Vec3d(*w['orig'])-centre).GetLength() for w in a)*2.8)
            eye=centre+n*extent+u*extent*.2+Gf.Vec3d(0,0,extent*.21)
        with Usd.EditContext(s,s.GetSessionLayer()):
            cam=UsdGeom.Camera.Define(s,'/FacadeCamera')
            transform=Gf.Matrix4d().SetLookAt(eye,centre,Gf.Vec3d(0,0,1)).GetInverse()
            cam.MakeMatrixXform().Set(transform)
            cam.GetFocalLengthAttr().Set(32.)
            cam.GetClippingRangeAttr().Set(Gf.Vec2f(.1,3000))
        from omni.kit.viewport.utility import get_active_viewport
        v=get_active_viewport()
        if v:v.camera_path='/FacadeCamera'
    def generate(self):
        stage=self.stage()
        if not stage:
            self.info.text='Open Concrete design before running the facade study.';return
        if self.generation is not None and not self.generation.done():return
        self.summary.text='Comparing feasible panel schedules...'
        self.generation=asyncio.ensure_future(self._generate(stage,self.scoped(),self.scope,self.budget.as_float,self.winter.as_float))
        return self.generation
    async def _generate(self,stage,ws,scope,budget,winter):
        try:
            total={k:sum(w['base'][k] for w in ws) for k in self.data['total']}
            result=await asyncio.to_thread(self.solve,dict(windows=ws,total=total),budget,winter)
            if self.stage()!=stage:return
            self.result=result
            self.result_stage=stage
            self.result_inputs=dict(scope=scope,windows=len(ws),budget=budget,winter=winter)
            self.total=total
            self.view_on=True
            self.draw()
            m=result['metrics'];rows=result['rows']
            pct=lambda num,den: f'{100*num/den:.1f}%' if den>0 else 'n/a'
            self.summary.text=(f"{scope}: {len(rows)} of {len(ws)} windows selected | {m['area']:.1f} / {budget:g} m2 of panels\n"
                f"2024 check: {m['summerCheck']:,.0f} kWh direct sun blocked ({pct(m['summerCheck'],total['summerCheck'])}); "
                f"{pct(m['winterCheck'],total['winterCheck'])} winter lost.\n"
                f"2023 design: {pct(m['winterFit'],total['winterFit'])} winter loss | {winter:g}% cap")
            ranked=sorted(rows,key=lambda r:r['opt']['summerCheck'],reverse=True)
            self.rows.text='\n'.join(f"{w['aspect']} {w['level'][-2:]}   #{w['tag']}   {o['name']} {o['depth']:.2f}m   {o['summerCheck']:.0f} kWh"
                for w,o in ((x['win'],x['opt']) for x in ranked)) or 'No panels selected.'
            self.info.text=f'Direct sun on window openings, not energy savings. Geometry stays local ({self.model_mb:.1f} MB USD).'
            carb.log_warn('FACADE_GENERATED '+json.dumps(dict(scope=scope,windows=len(ws),mods=len(rows),metrics=m,upper=result['upper']),sort_keys=True))
        except Exception as e:
            self.summary.text='Proposal failed. See the Kit log.'
            carb.log_error('FACADE_GENERATION_ERROR '+str(e))
            raise
    def show(self,enabled):
        self.view_on=enabled
        self.draw()
    def set_hour(self,h):
        self.preview_hour=h
        self.draw()
    def draw(self):
        s=self.stage()
        if not s:return
        with Usd.EditContext(s,s.GetSessionLayer()):
            for p in ('/FacadeProposal','/FacadeSun'):
                if s.GetPrimAtPath(p):s.RemovePrim(p)
            sun_vectors=self.data['previewSun']
            x,y,z=sun_vectors[str(self.preview_hour)]
            light=UsdLux.DistantLight.Define(s,'/FacadeSun')
            light.CreateIntensityAttr().Set(2300.)
            light.CreateAngleAttr().Set(.53)
            light.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(Gf.Vec3d(x,y,z),Gf.Vec3d(0),Gf.Vec3d(0,0,1)).GetInverse())
            if self.result is None or self.result_stage!=s or not self.view_on:return
            UsdGeom.Xform.Define(s,'/FacadeProposal')
            for row in self.result['rows']:
                self.render(s,row['win'],row['opt'])
    def render(self,s,w,o):
        origin=Gf.Vec3d(*w['orig']); u=Gf.Vec3d(*w['u'],0); n=Gf.Vec3d(*w['n'],0); vert=Gf.Vec3d(0,0,1)
        width=w['w']/2; h=w['h']; depth=o['depth']
        ps=[]
        if o['mode']=='top':
            hh=h+.1;end=hh-depth*math.tan(math.radians(o['tilt']))
            ps.append([(-width-.06,0,hh),(width+.06,0,hh),(width+.06,depth,end),(-width-.06,depth,end)])
        else:
            for sign in ((-1,1) if o['mode']=='both' else (-1,) if o['mode']=='left' else (1,)):
                k=sign*(width+.025);ps.append([(k,0,0),(k,depth,0),(k,depth,h+.10),(k,0,h+.10)])
        for i,corners in enumerate(ps):
            p=f"/FacadeProposal/w_{w['tag']}_{i}"
            m=UsdGeom.Mesh.Define(s,p)
            xyz=[Gf.Vec3f(*(origin+u*a+n*b+vert*c)) for a,b,c in corners]
            m.CreatePointsAttr(Vt.Vec3fArray(xyz))
            m.CreateFaceVertexCountsAttr([4]);m.CreateFaceVertexIndicesAttr([0,1,2,3])
            m.CreateDoubleSidedAttr(True);m.CreateSubdivisionSchemeAttr('none')
            m.CreateDisplayColorPrimvar().Set([Gf.Vec3f(.88,.38,.15)])
            prim=m.GetPrim()
            prim.SetDisplayName(f"Revit #{w['tag']} | {o['name']}")
            prim.CreateAttribute('facade:sourceRevitTag',Sdf.ValueTypeNames.String,custom=True).Set(w['tag'])
            prim.CreateAttribute('facade:sourceIfcGuid',Sdf.ValueTypeNames.String,custom=True).Set(w['guid'])
            prim.CreateRelationship('facade:sourceWindow',custom=True).AddTarget(w['p'])
    def save_csv(self):
        if not self.result or self.stage()!=self.result_stage:
            self.info.text='Generate a proposal before exporting.';return
        p=self.root/'facade'/'building-proposal.csv'
        with p.open('w',encoding='utf-8-sig',newline='') as f:
            out=csv.writer(f)
            out.writerow(['revit_tag','ifc_guid','level','aspect','suggestion','depth_m','tilt_deg','area_m2','era5_2023_summer_blocked_direct_kwh','era5_2024_summer_blocked_direct_kwh'])
            for r in self.result['rows']:
                w,o=r['win'],r['opt']
                out.writerow([w['tag'],w['guid'],w['level'],w['aspect'],o['name'],o['depth'],o['tilt'],round(o['area'],3),round(o['summerFit'],2),round(o['summerCheck'],2)])
        self.info.text=f'Saved {p.name} in the facade folder. This is a screening proposal.'
    def save_usd(self):
        s=self.stage()
        if not self.result or s!=self.result_stage or not self.result['rows']:
            self.info.text='Generate a proposal with selected panels before exporting.';return
        layer=Sdf.Layer.CreateAnonymous('.usda')
        delta=Usd.Stage.Open(layer)
        UsdGeom.SetStageUpAxis(delta,UsdGeom.Tokens.z)
        UsdGeom.SetStageMetersPerUnit(delta,1.)
        root=UsdGeom.Xform.Define(delta,'/FacadeProposal')
        root.GetPrim().SetDocumentation('Generated design overlay. Compose with Nordic-Concrete.usdc for context.')
        delta.SetDefaultPrim(root.GetPrim())
        for row in self.result['rows']:
            self.render(delta,row['win'],row['opt'])
        layer.customLayerData={'study': json.dumps(self.result_inputs)}
        p=self.root/'facade'/'building-proposal.usda'
        if not layer.Export(str(p)):raise OSError('Could not export proposal')
        self.info.text=f'Saved {p.name}. Overlay contains panels only; source BIM stays untouched.'
    def on_shutdown(self):
        self.sub=None
        if self.live_task:self.live_task.cancel()
        if self.start:self.start.cancel()
        if self.generation:self.generation.cancel()
        self.window.destroy()
