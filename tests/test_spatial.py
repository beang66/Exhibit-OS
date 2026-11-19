import copy
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('engine',ROOT/'engine.py')
engine=importlib.util.module_from_spec(spec);spec.loader.exec_module(engine)
BASE=engine.load(ROOT/'case001_spatial.json')


def code_present(report,code):
    return code in {x['code'] for x in report['issues']}


def test_baseline_shape_area_references():
    report=engine.validate(BASE)
    assert report['valid'],report
    assert report['metrics']['zones']==11
    assert report['metrics']['site_area_m2']==300
    assert report['metrics']['allocated_zone_area_m2']==300
    assert report['review_items']>=5  # no unearned safety/site approval


def test_invalid_schema_detected():
    doc=copy.deepcopy(BASE);doc['geometry_unit']='feet'
    assert code_present(engine.validate(doc),'SCHEMA')


def test_duplicate_zone_id_detected():
    doc=copy.deepcopy(BASE);doc['zones'][1]['id']=doc['zones'][0]['id']
    assert code_present(engine.validate(doc),'DUPLICATE_ID')


def test_zone_overlap_detected():
    doc=copy.deepcopy(BASE);doc['zones'][0]['polygon']=[[0,8.5],[2,8.5],[2,11.5],[0,11.5]]
    report=engine.validate(doc)
    assert not report['valid']
    assert code_present(report,'ZONE_OVERLAP')


def test_zone_outside_site_detected():
    doc=copy.deepcopy(BASE);doc['zones'][0]['polygon']=[[-1,9],[1,9],[1,12],[-1,12]]
    assert code_present(engine.validate(doc),'OUT_OF_SITE')


def test_asset_out_of_zone_detected():
    doc=copy.deepcopy(BASE);doc['assets'][0]['position']=[13,3,0]
    assert code_present(engine.validate(doc),'ASSET_OUT_OF_ZONE')


def test_clearance_warning_detected():
    doc=copy.deepcopy(BASE);doc['assets'][0]['position']=[1.2,1.2,0]
    assert code_present(engine.validate(doc),'SERVICE_CLEARANCE')


def test_missing_scene_ref_detected():
    doc=copy.deepcopy(BASE);doc['scenes'][0]['asset_ids']=['DOES-NOT-EXIST']
    assert code_present(engine.validate(doc),'SCENE_ASSET_REF')


def test_path_disconnect_detected():
    doc=copy.deepcopy(BASE)
    doc['circulation']['edges']=[e for e in doc['circulation']['edges'] if e['to']!='EXIT']
    assert code_present(engine.validate(doc),'PATH_DISCONNECTED')


def test_asset_change_marks_transitive_dependent_outputs_only():
    changed,delta=engine.change_asset(BASE,'PLC-ATLAS',0.5,0,'Move core display for layout comparison')
    assert changed['revision']==2
    assert changed['assets'][0]['position'] == [7.0,2.7,0]
    assert set(delta['stale_outputs']) == {'OUT-PLAN','OUT-RENDER-Z05','OUT-SCENE-Z05','OUT-BOM','OUT-COST','OUT-PROPOSAL'}
    assert 'OUT-SCENE-Z02' not in delta['stale_outputs']
    assert next(d for d in changed['deliverables'] if d['id']=='OUT-SCENE-Z02')['status']=='draft'
    assert engine.validate(changed)['valid']
    assert changed['revisions'][-1]['approval']=='unapproved'


def test_invalid_change_is_reported_not_approved():
    changed,delta=engine.change_asset(BASE,'PLC-ATLAS',20,0,'Intentionally invalid')
    assert code_present(engine.validate(changed),'ASSET_OUT_OF_ZONE')
    assert changed['lifecycle']=='concept_unapproved'
