#!/usr/bin/python
# ================================
# (C)2025 Dmytro Holub
# heap3d@gmail.com
# --------------------------------
# modo python
# EMAG
# utilites for placing item center
# ================================

import re
from typing import Optional

import modo
import modo.constants as c
import lx

from h3d_utilites.scripts.h3d_utils import (
    SELECTION_MODE,
    get_parent_index,
    get_instances,
    parent_items_to,
    duplicate_item_with_hierarchy,
    make_instance_with_hierarchy,
    match_pos_rot,
    match_pos,
    match_rot,
    match_scl,
    itype_str,
    remove_if_exist,
    item_get_position,
    item_set_position,
)


COLOR_PROCESSED = 'orange'
USERVAL_IGNORE_HIDDEN = 'h3d_propagate_ignore_hidden'
USERVAL_REGEX_PATTERN = 'h3d_propagate_regex'
REGEX_PATTERN = r'^(.*?)[._ (d)]*[ ().\d]*\d*\)?$'

VERTEX = SELECTION_MODE.VERTEX.value
EDGE = SELECTION_MODE.EDGE.value
POLYGON = SELECTION_MODE.POLYGON.value
ITEM = SELECTION_MODE.ITEM.value

SELECTION_LOC = 'selection loc'
NORMAL_DIRECTION_LOC = 'normal direction loc'
CENTER_LOC = 'center loc'
ORIGINAL_LOC = 'original loc'
RESET_LOC = 'reset loc'
RESULT_LOC_COLOR = 'red'
RESULT_LOC_NAME_PREFIX = 'selection loc '


def get_selected_components(mesh: modo.Mesh, selection_mode: str) -> list:
    if not mesh or not isinstance(mesh, modo.Mesh):
        raise TypeError('Invalid mesh provided.')

    if not mesh.geometry:
        raise ValueError('Mesh has no geometry.')

    if selection_mode == VERTEX:
        if vertices := mesh.geometry.vertices:
            return vertices.selected
    elif selection_mode == EDGE:
        if edges := mesh.geometry.edges:
            return edges.selected
    elif selection_mode == POLYGON:
        if polygons := mesh.geometry.polygons:
            return polygons.selected

    return []


def select_components(mesh: modo.Mesh, select_type: str, components: list):
    if not mesh or not isinstance(mesh, modo.Mesh):
        raise TypeError('Invalid mesh provided.')

    if not mesh.geometry:
        raise ValueError('Mesh has no geometry.')

    lx.eval(f'select.type {select_type}')
    if select_type not in (VERTEX, EDGE, POLYGON):
        return

    lx.eval(f'select.drop {select_type}')

    if select_type == VERTEX:
        if mesh.geometry.vertices:
            mesh.geometry.vertices.select(vertices=components)
    if select_type == EDGE:
        if mesh.geometry.edges:
            mesh.geometry.edges.select(edges=components)
    if select_type == POLYGON:
        if mesh.geometry.polygons:
            mesh.geometry.polygons.select(polygons=components)


def create_loc_at_selection(mesh: modo.Mesh, select_type: str, name: Optional[str] = None) -> modo.Item:
    if not mesh:
        raise TypeError('No mesh provided.')

    lx.eval('workPlane.reset')
    ref_system_id = lx.eval('item.refSystem ?')
    lx.eval('item.refSystem {}')

    mesh.select(replace=True)
    lx.eval(f'item.editorColor {COLOR_PROCESSED}')

    if not is_component_mode(select_type):
        drop_components_selection()
        lx.eval(f'select.type {VERTEX}')
    else:
        lx.eval(f'select.type {select_type}')

    lx.eval('workPlane.fitSelect')
    drop_components_selection()

    lx.eval(f'select.type {ITEM}')
    locator = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=name)

    locator.select(replace=True)
    lx.eval('item.matchWorkplane pos')
    lx.eval('item.matchWorkplane rot')

    lx.eval('workPlane.reset')
    if ref_system_id:
        lx.eval(f'item.refSystem {{{ref_system_id}}}')

    return locator


def is_component_mode(select_type: str) -> bool:
    return select_type in (VERTEX, EDGE, POLYGON)


def drop_components_selection():
    lx.eval(f'select.type {VERTEX}')
    lx.eval(f'select.drop {VERTEX}')

    lx.eval(f'select.type {EDGE}')
    lx.eval(f'select.drop {EDGE}')

    lx.eval(f'select.type {POLYGON}')
    lx.eval(f'select.drop {POLYGON}')


def place_center_at_locator(mesh: modo.Mesh, locator: modo.Item) -> modo.Mesh:
    if not mesh or not isinstance(mesh, modo.Mesh):
        raise TypeError('No mesh provided.')

    if not locator:
        raise TypeError('No locator provided.')

    parent = mesh.parent
    hierarchy_index = mesh.parentIndex if parent else mesh.rootIndex
    mesh.select(replace=True)
    lx.eval(f'item.editorColor {COLOR_PROCESSED}')

    mesh.select(replace=True)
    locator.select()
    lx.eval('item.parent inPlace:1')

    mesh.select(replace=True)
    lx.eval('transform.freeze')

    lx.eval(f'item.parent parent:{{}} inPlace:1 position:{hierarchy_index}')

    if parent is not None:
        parent.select()
        lx.eval(f'item.parent inPlace:1 position:{hierarchy_index}')

    return mesh


def update_instance(new_mesh: modo.Mesh, old_mesh: modo.Mesh) -> list[modo.Item]:
    updated_instances = []
    targets = get_instances(old_mesh)

    parent_items_to([new_mesh,], old_mesh.parent, get_parent_index(old_mesh))

    tmp_loc = modo.Scene().addItem(itype='locator')
    for target in targets:
        instance_item = make_instance_with_hierarchy(new_mesh)
        if instance_item.type != itype_str(c.MESHINST_TYPE):
            raise TypeError('Failed to create mesh instance item.')

        match_pos_rot(tmp_loc, old_mesh)
        parent_items_to([instance_item,], tmp_loc)

        match_pos_rot(tmp_loc, target)
        match_scl(tmp_loc, target)
        parent_items_to([instance_item,], target.parent, get_parent_index(target))

        updated_instances.append(instance_item)

    remove_if_exist(tmp_loc, True)
    remove_if_exist(old_mesh, True)

    return updated_instances


def get_selected(visible: bool) -> list[modo.Item]:
    if visible:
        return [
            i
            for i in modo.Scene().selectedByType(itype=c.LOCATOR_TYPE, superType=True)
            if is_visible(i)
        ]
    else:
        return modo.Scene().selectedByType(itype=c.LOCATOR_TYPE, superType=True)


def is_visible(item: modo.Item) -> bool:
    if not is_local_visible(item):
        return False

    parents = item.parents
    if not parents:
        return True

    if any(map(lambda x: is_visible_alloff(x), parents)):
        return False

    return True


def is_visible_alloff(item: modo.Item) -> bool:
    visible_channel = item.channel('visible')
    if not visible_channel:
        return False

    visible = str(visible_channel.get())

    return visible == 'allOff'


def is_local_visible(item: modo.Item) -> bool:
    visible_channel = item.channel('visible')
    if not visible_channel:
        return False

    visible = str(visible_channel.get())
    visible_values = {
        'default': True,
        'on': True,
        'off': False,
        'allOff': False,
    }

    result = visible_values.get(visible, False)
    return result


def get_all_items(visible: bool) -> list[modo.Item]:
    if visible:
        return [
            item
            for item in modo.Scene().items(itype=c.LOCATOR_TYPE, superType=True)
            if is_visible(item)
        ]
    else:
        return [
            item
            for item in modo.Scene().items(itype=c.LOCATOR_TYPE, superType=True)
        ]


def is_name_similar(name: str, template: str, regex_pattern=REGEX_PATTERN) -> bool:
    template_match = re.search(regex_pattern, template)

    if not template_match:
        template_stripped = template
    else:
        if template_match.groups():
            template_stripped = template_match.group(1)
        else:
            start, end = template_match.span()
            template_stripped = template[start:end]

    name_match = re.search(regex_pattern, name)

    if not name_match:
        name_sripped = name
    else:
        if name_match.groups():
            name_sripped = name_match.group(1)
        else:
            start, end = name_match.span()
            name_sripped = name[start:end]

    if template_stripped.strip() == name_sripped.strip():
        return True

    return False


def reparent_children(source: modo.Item, target: modo.Item):
    if not source or not target:
        raise TypeError('Source or target item is None.')

    for child in source.children():
        parent_items_to([child,], target, get_parent_index(child))


def update_center(
        mesh: modo.Mesh,
        select_type: str,
        components: list,
        align_pos: bool = True,
        align_rot: bool = True
        ) -> modo.Mesh:
    if not mesh or not isinstance(mesh, modo.Mesh):
        raise TypeError('Invalid mesh provided.')

    if not mesh.geometry.numVertices:
        return mesh

    original_parent = mesh.parent
    original_parent_index = get_parent_index(mesh)
    select_components(mesh, select_type, components)

    # store mesh original transforms
    original_loc: modo.Item = modo.Scene().addItem(itype=c.LOCATOR_TYPE)
    if not original_loc:
        raise RuntimeError('Failed to create original transforms locator.')
    parent_items_to((original_loc,), mesh, inplace=False)
    parent_items_to((original_loc,), None, inplace=True)

    # reset mesh transforms
    parent_items_to((mesh,), None, inplace=True)
    mesh.select(replace=True)
    lx.eval('transform.reset all')

    # store mesh selection transforms
    selection_loc = create_loc_at_selection(mesh, select_type, name='tmp center')
    parent_items_to((selection_loc,), mesh, inplace=True)

    # restore mesh original transforms with stored new center transforms
    parent_items_to((mesh,), original_loc, inplace=False)

    # restore mesh parenting
    parent_items_to((mesh,), original_parent, index=original_parent_index, inplace=True)

    modo.Scene().removeItems(original_loc)

    # unparent selection locator to not duplicate with mesh
    parent_items_to((selection_loc,), None, inplace=True)

    # create new center locator
    new_center_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE)
    if not new_center_loc:
        raise RuntimeError('Failed to create new center locator.')
    parent_items_to((new_center_loc,), mesh, inplace=False)
    parent_items_to((new_center_loc,), None, inplace=True)

    if align_pos:
        match_pos(new_center_loc, selection_loc)
    if align_rot:
        match_rot(new_center_loc, selection_loc)

    # duplicate mesh with hierarchy to propagate
    new_mesh = duplicate_item_with_hierarchy(mesh)
    if not isinstance(new_mesh, modo.Mesh):
        raise TypeError('Failed to duplicate mesh.')

    place_center_at_locator(new_mesh, new_center_loc)

    modo.Scene().removeItems(selection_loc)
    modo.Scene().removeItems(new_center_loc)

    update_instance(new_mesh, mesh)

    return new_mesh


def numparents(item: modo.Item) -> int:
    if not item.parents:
        return 0
    return len(item.parents)

def align_center_to_item(mesh: modo.Mesh, center: modo.Item) -> modo.Mesh:
    instances = get_instances(mesh)

    if not instances:
        updated_mesh = place_center_at_locator(mesh, center)
    else:
        updated_mesh, _ = place_center_at_locator_for_instance_source(mesh, center)

    return updated_mesh


def place_center_at_locator_for_instance_source(mesh: modo.Mesh, center: modo.Item) -> tuple[modo.Mesh, list[modo.Item]]:
    if not mesh:
        raise TypeError('Mesh is not provided.')

    if not center:
        raise TypeError('Center item is not provided.')

    item_copy = duplicate_item_with_hierarchy(mesh)
    if not isinstance(item_copy, modo.Mesh):
        raise TypeError('Failed to duplicate source mesh.')

    updated_mesh = place_center_at_locator(item_copy, center)
    updated_instances = update_instance(item_copy, mesh)

    return (updated_mesh, updated_instances)


def orient_z_axis_to_normal(mesh: modo.Mesh, selection_mode: str) -> modo.Mesh:
    result_loc = create_oriented_z_axis_to_normal_locator(mesh, selection_mode)
    updated_mesh = align_center_to_item(mesh, result_loc)

    remove_if_exist(result_loc, True)

    return updated_mesh


def place_orient_z_axis_to_normal_locator(mesh: modo.Mesh, selection_mode: str) -> modo.Item:
    result_loc = create_oriented_z_axis_to_normal_locator(mesh, selection_mode)
    result_loc.select(replace=True)
    lx.eval(f'item.editorColor {RESULT_LOC_COLOR}')

    return result_loc


def create_oriented_z_axis_to_normal_locator(mesh: modo.Mesh, selection_mode: str) -> modo.Item:

    selection_loc = create_loc_at_selection(mesh, selection_mode, SELECTION_LOC)


    mesh_parent = mesh.parent
    mesh_parent_index = get_parent_index(mesh)

    original_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=ORIGINAL_LOC)
    reset_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=RESET_LOC)
    parent_items_to((original_loc, reset_loc), mesh, inplace=False)
    parent_items_to((original_loc, reset_loc), None, inplace=True)

    parent_items_to((mesh, selection_loc), reset_loc, inplace=True)
    reset_loc.select(replace=True)
    lx.eval('transform.reset all')

    match_pos(selection_loc, mesh)

    normal_direction_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=NORMAL_DIRECTION_LOC)
    parent_items_to((normal_direction_loc,), selection_loc, inplace=False)
    normal_direction_loc.select(replace=True)
    lx.eval('transform.channel pos.Y 0.1')
    parent_items_to((normal_direction_loc,), None, inplace=True)

    center_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=CENTER_LOC)
    center_loc.select(replace=True)
    normal_direction_loc.select()
    lx.eval('constraintDirection')
    lx.eval('item.channel chanModify$up.X 0.0')
    lx.eval('item.channel chanModify$up.Y 0.0')
    lx.eval('item.channel chanModify$up.Z 1.0')

    result_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=f'{RESULT_LOC_NAME_PREFIX}{mesh.name}')
    parent_items_to((result_loc,), center_loc, inplace=False)
    parent_items_to((result_loc,), reset_loc, inplace=True)

    parent_items_to((reset_loc,), original_loc, inplace=False)
    parent_items_to((mesh,), mesh_parent, index=mesh_parent_index, inplace=True)
    parent_items_to((result_loc,), None, inplace=True)

    remove_if_exist(normal_direction_loc, True)
    remove_if_exist(selection_loc, True)
    remove_if_exist(center_loc, True)
    remove_if_exist(original_loc, True)

    return result_loc


def match_z_axis(source: modo.Item, target: modo.Item):
    if not source or not target:
        raise TypeError('Source or target item is None.')

    selection_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=SELECTION_LOC)
    parent_items_to((selection_loc,), target, inplace=False)
    parent_items_to((selection_loc,), None, inplace=True)

    source_parent = source.parent
    source_parent_index = get_parent_index(source)

    original_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=ORIGINAL_LOC)
    reset_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=RESET_LOC)
    parent_items_to((original_loc, reset_loc), source, inplace=False)
    parent_items_to((original_loc, reset_loc), None, inplace=True)

    parent_items_to((source, target), reset_loc, inplace=True)
    reset_loc.select(replace=True)
    lx.eval('transform.reset all')

    match_pos(selection_loc, source)

    normal_direction_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=NORMAL_DIRECTION_LOC)
    parent_items_to((normal_direction_loc,), selection_loc, inplace=False)
    normal_direction_loc.select(replace=True)
    lx.eval('transform.channel pos.Y 0.1')
    parent_items_to((normal_direction_loc,), None, inplace=True)

    center_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=CENTER_LOC)
    center_loc.select(replace=True)
    normal_direction_loc.select()
    lx.eval('constraintDirection')
    lx.eval('item.channel chanModify$up.X 0.0')
    lx.eval('item.channel chanModify$up.Y 0.0')
    lx.eval('item.channel chanModify$up.Z 1.0')

    result_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=f'{RESULT_LOC_NAME_PREFIX}{source.name}')
    parent_items_to((result_loc,), center_loc, inplace=False)
    parent_items_to((result_loc,), reset_loc, inplace=True)

    parent_items_to((reset_loc,), original_loc, inplace=False)
    parent_items_to((result_loc,), None, inplace=True)
    parent_items_to((source,), result_loc, inplace=False)
    parent_items_to((source,), None, inplace=True)

    remove_if_exist(normal_direction_loc, True)
    remove_if_exist(selection_loc, True)
    remove_if_exist(center_loc, True)
    remove_if_exist(original_loc, True)
    remove_if_exist(result_loc, True)

    parent_items_to((source,), source_parent, index=source_parent_index, inplace=True)


def align_pos_x(mesh: modo.Mesh, selection_mode: str) -> modo.Mesh:
    selection_loc = create_loc_at_selection(mesh, selection_mode, name=SELECTION_LOC)
    center_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=CENTER_LOC)
    parent_items_to((center_loc,), mesh, inplace=False)
    parent_items_to((selection_loc,), center_loc, inplace=True)

    result_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=f'{RESULT_LOC_NAME_PREFIX}{mesh.name}')
    parent_items_to((result_loc,), center_loc, inplace=False)

    selection_pos = item_get_position(selection_loc)
    result_pos = modo.Vector3(selection_pos.x, 0, 0)
    item_set_position(result_loc, result_pos)
    parent_items_to((result_loc,), None, inplace=True)
    updated_mesh = align_center_to_item(mesh, result_loc)

    remove_if_exist(center_loc, True)
    remove_if_exist(result_loc, True)

    return updated_mesh


def align_pos_y(mesh: modo.Mesh, selection_mode: str) -> modo.Mesh:
    selection_loc = create_loc_at_selection(mesh, selection_mode, name=SELECTION_LOC)
    center_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=CENTER_LOC)
    parent_items_to((center_loc,), mesh, inplace=False)
    parent_items_to((selection_loc,), center_loc, inplace=True)

    result_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=f'{RESULT_LOC_NAME_PREFIX}{mesh.name}')
    parent_items_to((result_loc,), center_loc, inplace=False)

    selection_pos = item_get_position(selection_loc)
    result_pos = modo.Vector3(0, selection_pos.y, 0)
    item_set_position(result_loc, result_pos)
    parent_items_to((result_loc,), None, inplace=True)
    updated_mesh = align_center_to_item(mesh, result_loc)

    remove_if_exist(center_loc, True)
    remove_if_exist(result_loc, True)

    return updated_mesh


def align_pos_z(mesh: modo.Mesh, selection_mode: str) -> modo.Mesh:
    selection_loc = create_loc_at_selection(mesh, selection_mode, name=SELECTION_LOC)
    center_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=CENTER_LOC)
    parent_items_to((center_loc,), mesh, inplace=False)
    parent_items_to((selection_loc,), center_loc, inplace=True)

    result_loc = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=f'{RESULT_LOC_NAME_PREFIX}{mesh.name}')
    parent_items_to((result_loc,), center_loc, inplace=False)

    selection_pos = item_get_position(selection_loc)
    result_pos = modo.Vector3(0, 0, selection_pos.z)
    item_set_position(result_loc, result_pos)
    parent_items_to((result_loc,), None, inplace=True)
    updated_mesh = align_center_to_item(mesh, result_loc)

    remove_if_exist(center_loc, True)
    remove_if_exist(result_loc, True)

    return updated_mesh
