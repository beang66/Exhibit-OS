"""The placer and validator share one declared service-clearance policy.

Synthetic metre geometry only. Contact is not an area overlap; these checks do
not certify accessibility, maintenance operations or public egress.
"""
from copy import deepcopy

import pytest
from shapely.affinity import rotate
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from engine import EPS, asset_shape, service_envelope, validate
from general_layout import FeasibilityError, _place_assets, _routing, generate_layouts


def coordinates(shape):
    return [list(point) for point in list(shape.exterior.coords)[:-1]]


def asset(identifier='DISPLAY',zone='A',clearance=.5,position=(0,0),rotation=0):
    return {'id':identifier,'name':identifier,'zone_id':zone,'type':'test_exhibit',
        'position':[*position,0],'rotation_deg':rotation,'dimensions_m':[2,2,1],
        'service_clearance_m':clearance,'status':'concept_unapproved','evidence':'Synthetic test footprint'}


def geometry_model(zones,assets,obstacles=()):
    """A valid small model with a real connected corridor below the test assets."""
    floor=unary_union(list(zones.values()))
    assert floor.geom_type=='Polygon'
    left,bottom,right,top=floor.bounds
    route_y=max(shape.bounds[1] for shape in zones.values())+.05
    section=floor.intersection(LineString([(left-1,route_y),(right+1,route_y)]))
    assert section.geom_type=='LineString'
    nodes=[{'id':'ENT','point':[section.bounds[0],route_y]},
           {'id':'EXIT','point':[section.bounds[2],route_y]}]
    for identifier,shape in zones.items():
        point=[shape.representative_point().x,route_y]
        assert shape.covers(Point(point))
        nodes.append({'id':'ACCESS-'+identifier,'point':point})
    ordered=sorted(nodes,key=lambda node:node['point'][0])
    edges=[{'id':f'ROUTE-{i}','from':a['id'],'to':b['id'],'width_m':.1,
            'status':'synthetic_geometry_test'} for i,(a,b) in enumerate(zip(ordered,ordered[1:]))]
    return {'schema_version':'0.8.2','project_id':'CLEARANCE-TEST','case_id':'CLEARANCE-TEST',
        'revision':1,'lifecycle':'concept_unapproved','geometry_unit':'m',
        'coordinate_system':'local_xy_m_z_up',
        'source_data':{'notion_db':'','record_count':len(zones),'verified_fields':[],'source_date':'test'},
        'site':{'id':'SITE','boundary':coordinates(floor),'nominal_area_m2':floor.area,'height_m':3,
            'status':'assumed_not_surveyed','evidence':'Synthetic test site',
            'obstacles':[{'id':f'OBSTACLE-{i}','polygon':coordinates(shape)} for i,shape in enumerate(obstacles)],
            'entrances':[{'id':'ENTRY','point':nodes[0]['point'],'status':'unverified'}],
            'exits':[{'id':'EXIT','point':nodes[1]['point'],'status':'unverified'}]},
        'zones':[{'id':identifier,'name':identifier,'code':'ZN-EXP','role':'public',
            'intended_area_m2':shape.area,'polygon':coordinates(shape),'message':'Test zone',
            'evidence_status':'synthetic','access_node_id':'ACCESS-'+identifier,'scene_ids':[]}
            for identifier,shape in zones.items()],
        'assets':deepcopy(assets),'scenes':[],'rules':[],'deliverables':[],'revisions':[],
        'risk_register':[], 'circulation':{'nodes':nodes,'edges':edges,
            'entrance_node_id':'ENT','exit_node_id':'EXIT'}}


def placed(zones,assets,obstacles=()):
    return _place_assets(unary_union(list(zones.values())),list(obstacles),zones,assets,
                         seed=21,variant=0,site_height=3)


def errors(model):
    return {item['code'] for item in validate(model)['issues'] if item['severity']=='error'}


@pytest.mark.parametrize('rotation',(0,45,90))
@pytest.mark.parametrize('clearance',(0,.5))
def test_service_envelope_has_analytic_rectangle_area_at_every_rotation(rotation,clearance):
    item=asset(clearance=clearance,rotation=rotation)
    envelope=service_envelope(asset_shape(item),clearance)
    # A 2x2 rectangle plus the declared margin on EACH side, in local coordinates.
    expected=rotate(box(-1-clearance,-1-clearance,1+clearance,1+clearance),rotation,origin=(0,0))
    assert envelope.area==pytest.approx((2+2*clearance)**2,abs=1e-10)
    assert envelope.symmetric_difference(expected).area<1e-10
    assert validate(geometry_model({'A':box(-4,-4,4,4)},[item]))['valid']


def test_corner_only_obstacle_is_rejected_by_placer_and_validator():
    zones={'A':box(-1.5,-1.5,1.5,1.5)}
    obstacle=box(1.4,1.4,1.49,1.49)
    item=asset()
    # This is the actual old mismatch: the obstacle is beyond the round corner
    # but inside the required square service corner. Neither footprint collides.
    assert asset_shape(item).buffer(.5).intersection(obstacle).area==0
    report=validate(geometry_model(zones,[item],[obstacle]))
    assert {issue['code'] for issue in report['issues'] if issue['severity']=='error'}=={'OBSTACLE_SERVICE_CLEARANCE'}
    with pytest.raises(FeasibilityError) as failure:placed(zones,[item],[obstacle])
    assert failure.value.code=='ASSET_NOT_FIT'
    assert failure.value.details['entity']=='DISPLAY'
    assert failure.value.details['zone_id']=='A'


def test_chamfered_zone_cannot_accept_only_the_old_round_service_corners():
    zone=Polygon([[-1.5,-2],[1.5,-2],[2,-1.5],[2,1.5],
                  [1.5,2],[-1.5,2],[-2,1.5],[-2,-1.5]])
    item=asset(clearance=1)
    assert zone.covers(asset_shape(item).buffer(1))
    assert errors(geometry_model({'A':zone},[item]))=={'SERVICE_CLEARANCE'}
    with pytest.raises(FeasibilityError) as failure:placed({'A':zone},[item])
    assert failure.value.code=='ASSET_NOT_FIT'


@pytest.mark.parametrize('kind',('edge','point'))
def test_exact_contact_with_fixed_obstacle_is_accepted(kind):
    zones={'A':box(-1.5,-1.5,1.5,1.5),'B':box(1.5,-1.5,3,3)}
    obstacle=box(1.5,-.25,2,.25) if kind=='edge' else box(1.5,1.5,2,2)
    result=placed(zones,[asset()],[obstacle])
    assert result[0]['position'][:2]==[0,0]
    report=validate(geometry_model(zones,result,[obstacle]))
    assert report['valid'],report


@pytest.mark.parametrize('factor,accepted',((.5,True),(2,False)))
def test_fixed_obstacle_overlap_uses_area_epsilon_on_both_paths(factor,accepted):
    zones={'A':box(-1.5,-1.5,1.5,1.5),'B':box(1.5,-1.5,3,1.5)}
    # One metre vertical intersection makes overlap area exactly the x intrusion.
    obstacle=box(1.5-EPS*factor,-.5,2,.5)
    report=validate(geometry_model(zones,[asset()],[obstacle]))
    assert report['valid'] is accepted,report
    if accepted:
        result=placed(zones,[asset()],[obstacle])
        assert result[0]['position'][:2]==[0,0]
    else:
        assert 'OBSTACLE_SERVICE_CLEARANCE' in {i['code'] for i in report['issues']}
        with pytest.raises(FeasibilityError) as failure:placed(zones,[asset()],[obstacle])
        assert failure.value.code=='ASSET_NOT_FIT'


@pytest.mark.parametrize('factor,accepted',((0,True),(.5,True),(2,False)))
def test_zone_containment_uses_length_epsilon_on_both_paths(factor,accepted):
    intrusion=EPS*factor
    zones={'A':box(-1.5+intrusion,-1.5,1.5-intrusion,1.5)}
    report=validate(geometry_model(zones,[asset()]))
    assert report['valid'] is accepted,report
    if accepted:
        result=placed(zones,[asset()])
        assert result[0]['position'][:2]==[0,0]
        assert validate(geometry_model(zones,result))['valid']
    else:
        assert 'SERVICE_CLEARANCE' in {i['code'] for i in report['issues']}
        with pytest.raises(FeasibilityError) as failure:placed(zones,[asset()])
        assert failure.value.code=='ASSET_NOT_FIT'


@pytest.mark.parametrize('gap',(0,.02))
def test_two_declared_clearances_are_counted_once_without_hidden_five_centimetres(gap):
    zones={'A':box(-1.25,-1.25,1.25,1.25),'B':box(1.25+gap,-1.75,4.75+gap,1.75)}
    if gap:zones['GAP']=box(1.25,-1.25,1.25+gap,1.25)
    result=placed(zones,[asset('FIRST','A',.25),asset('SECOND','B',.75)])
    by_id={item['id']:item for item in result}
    assert by_id['FIRST']['position'][:2]==[0,0]
    assert by_id['SECOND']['position'][:2]==[3+gap,0]
    physical_gap=asset_shape(by_id['FIRST']).distance(asset_shape(by_id['SECOND']))
    assert physical_gap==pytest.approx(.25+.75+gap)
    report=validate(geometry_model(zones,result))
    assert report['valid'],report


def test_zero_service_clearance_does_not_add_an_implicit_spacing_rule():
    zones={'A':box(-1,-2,1,2),'B':box(1,-2,3,2)}
    result=placed(zones,[asset('FIRST','A',0),asset('SECOND','B',0)])
    assert result[0]['position'][:2]==[0,0]
    assert result[1]['position'][:2]==[2,0]
    assert asset_shape(result[0]).distance(asset_shape(result[1]))==0
    assert validate(geometry_model(zones,result))['valid']


@pytest.mark.parametrize('factor,accepted',((.5,True),(2,False)))
def test_two_asset_envelopes_keep_the_existing_overlap_area_threshold(factor,accepted):
    zones={'A':box(-1.25,-1.25,1.25,1.25),'B':box(1.25,-1.75,4.75,1.75)}
    # The common envelope edge is 2.5m. Both x offsets remain below the zone EPS.
    second_x=3-EPS*factor/2.5
    model=geometry_model(zones,[asset('FIRST','A',.25),asset('SECOND','B',.75,(second_x,0))])
    report=validate(model)
    assert report['valid'] is accepted,report
    if not accepted:assert errors(model)=={'ASSET_SERVICE_CLEARANCE'}


def test_exact_service_fit_generates_and_validates_a_complete_candidate():
    # Two 3x3 zones, each containing a 2x2 exhibit plus 0.5m on every side.
    # The service envelopes touch. The declared corridor runs below the exhibits.
    program={'project_id':'CLEARANCE-GEN','case_id':'CLEARANCE-GEN','geometry_unit':'m',
        'site':{'boundary':[[0,0],[6,0],[6,3],[0,3]],'height_m':3,'obstacles':[],
            'entrances':[{'id':'ENTRY','point':[0,.25]}],'exits':[{'id':'EXIT','point':[6,.25]}]},
        'zones':[{'id':key,'name':key,'target_area_m2':9,'min_area_m2':9} for key in ('A','B')],
        'assets':[asset('FIRST','A'),asset('SECOND','B')],'route_width_m':.4,
        'visitor_sequence':['A','B']}
    original=deepcopy(program)
    generated=generate_layouts(program,count=1,resolution=.5)
    assert generated['valid_count']==1
    model=generated['candidates'][0]['model']
    assert validate(model)['valid']
    assert len(model['assets'])==2
    assert all(item['service_clearance_m']==.5 for item in model['assets'])
    assert model['lifecycle']=='concept_unapproved' and program==original


def test_blocked_portal_reports_structured_entity_for_input_recovery():
    site=box(0,0,10,10)
    with pytest.raises(FeasibilityError) as failure:
        _routing(site,[box(0,0,1,10)],[{'id':'A','polygon':coordinates(site)}],[],
            {'entrances':[{'id':'ENTRY-TEST','point':[0,5]}],
             'exits':[{'id':'EXIT-TEST','point':[10,5]}]},width=1.2,resolution=.5)
    assert failure.value.code=='PORTAL_BLOCKED'
    assert failure.value.details=={'entity':'ENTRY-TEST'}
