#!/usr/bin/python
# ================================
# (C)2026 Dmytro Holub
# heap3d@gmail.com
# --------------------------------
# modo python
# align item z-axis to selection normal
# ================================

from typing import Optional

import modo
import modo.constants as c

from h3d_propagate_tools.scripts.center_utilites import (
    get_selected_components,
    create_loc_at_selection,
    match_z_axis,
)

from h3d_utilites.scripts.h3d_utils import (
    execution_time_alarm,
    get_selection_mode,
    select_if_exists,
    remove_if_exist,
    )


@execution_time_alarm('Set Item Center > Align Item Z-Axis to Normal')
def main():
    selected_meshes: list[modo.Mesh] = modo.Scene().selectedByType(itype=c.MESH_TYPE)
    if not selected_meshes:
        modo.dialogs.alert('No mesh selected', 'Please select at least one mesh to continue.')
        return

    selected_items = modo.Scene().selectedByType(itype=c.LOCATOR_TYPE, superType=True)

    items_to_align = set(selected_items) - set(selected_meshes)
    if not items_to_align:
        modo.dialogs.alert('No items to align', 'Please select at least one item to align.')
        return

    selection_mode = get_selection_mode()
    selected_components: list = list()
    source_mesh: Optional[modo.Mesh] = None

    for mesh in selected_meshes[::-1]:
        selected_components = get_selected_components(mesh, selection_mode)
        if selected_components:
            source_mesh = mesh
            break

    if not selected_components or not source_mesh:
        modo.dialogs.alert('No components selected', 'Please select at least one component to continue.')
        return

    selection_loc = create_loc_at_selection(source_mesh, selection_mode)

    for item in items_to_align:
        match_z_axis(item, selection_loc)

    select_if_exists((selection_loc,))

    remove_if_exist(selection_loc, True)


if __name__ == '__main__':
    main()
