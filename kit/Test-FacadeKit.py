import asyncio, csv, hashlib, json, time
import omni.kit.app
from pxr import Usd,UsdGeom

async def main():
    app=omni.kit.app.get_app()
    try:
        import nordic_facade as mod
        for _ in range(1000):
            x=mod.instance
            if x is not None and x.stage() is not None:break
            await app.next_update_async()
        assert x and x.stage(), 'Concrete stage did not open'
        source=x.root/'geometry'/'Nordic-Concrete.usdc'
        digest=lambda:hashlib.sha256(source.read_bytes()).hexdigest()
        before=digest()
        st=x.stage()
        for w in x.data['windows']:
            p=st.GetPrimAtPath(w['p'])
            assert p and p.GetAttribute('nordic:ifcGuid').Get()==w['guid']
        assert x.data['aspects']==dict(NW=113,SE=99,SW=26,NE=27)
        x.frame()
        x.pick()
        x.verify()
        await asyncio.wait_for(x.live_task,20)
        live=x.identity.text
        outcomes={}
        for budget in (25,80):
            x.budget.set_value(budget)
            start=time.monotonic()
            await asyncio.wait_for(x.generate(),75)
            m=x.result['metrics'].copy()
            m.update(mods=len(x.result['rows']),elapsed=round(time.monotonic()-start,2),upper=x.result['upper'])
            assert 0<m['area']<=budget+1e-8 and m['summerCheck']>0
            assert m['winterFit']<=x.total['winterFit']*.2+1e-8
            assert m['summerFit']<=m['upper']+1e-8
            assert st.GetPrimAtPath('/FacadeProposal')
            outcomes[budget]=m
        assert outcomes[80]['summerCheck']>outcomes[25]['summerCheck']
        panel=next(iter(st.GetPrimAtPath('/FacadeProposal').GetChildren()))
        src=panel.GetAttribute('facade:sourceRevitTag').Get()
        x.ctx.get_selection().set_selected_prim_paths([str(panel.GetPath())],False)
        for _ in range(5):await app.next_update_async()
        assert x.anchor['tag']==src,(x.anchor['tag'],src)
        x.verify()
        await asyncio.wait_for(x.live_task,20)
        live_panel=x.identity.text
        x.show(False);assert not st.GetPrimAtPath('/FacadeProposal')
        x.show(True);assert st.GetPrimAtPath('/FacadeProposal')
        x.set_hour(18);assert st.GetPrimAtPath('/FacadeSun')
        x.save_csv()
        x.save_usd()
        d=x.root/'facade'
        with (d/'building-proposal.csv').open(encoding='utf-8-sig') as f:
            ids={e['revit_tag']:e['ifc_guid'] for e in csv.DictReader(f)}
        assert len(ids)==outcomes[80]['mods'] and src in ids
        overlay=Usd.Stage.Open(str(d/'building-proposal.usda'))
        assert overlay.GetDefaultPrim().GetPath() == '/FacadeProposal'
        assert UsdGeom.GetStageMetersPerUnit(overlay)==1.
        for p in overlay.GetDefaultPrim().GetChildren():
            assert p.IsA(UsdGeom.Mesh)
            assert ids[p.GetAttribute('facade:sourceRevitTag').Get()]==p.GetAttribute('facade:sourceIfcGuid').Get()
            assert st.GetPrimAtPath(p.GetRelationship('facade:sourceWindow').GetTargets()[0])
        assert digest()==before
        x.set_scope('SE')
        x.budget.set_value(25)
        await asyncio.wait_for(x.generate(),75)
        assert x.result_inputs['windows']==99 and len(x.result['rows'])>0
        assert all(r['win']['aspect']=='SE' for r in x.result['rows'])
        out=dict(live=live,live_panel=live_panel,generated_panel_source=src,windows=len(x.by_tag),aspects=x.data['aspects'],budgets=outcomes,baseline=x.data['total'],usd_source_bytes=source.stat().st_size,usd_overlay_bytes=(d/'building-proposal.usda').stat().st_size,csv_bytes=(d/'building-proposal.csv').stat().st_size,southeast_changes=len(x.result['rows']))
        (d/'building-verification.json').write_text(json.dumps(out,indent=2),encoding='utf8')
        print('BUILDING_KIT_PASS '+json.dumps(out),flush=True)
        app.post_quit(0)
    except Exception:
        import traceback
        print('BUILDING_KIT_FAIL '+traceback.format_exc(),flush=True)
        app.post_quit(1)
asyncio.ensure_future(main())
