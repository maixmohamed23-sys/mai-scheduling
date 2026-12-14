"""Legacy stage names used by the original thesis input ZIP."""


def legacy_stage(machine_name):
    for fragment, stage in (
        ('printing', 'P1'), ('drylaminasi', 'P2'), ('extrusion', 'P3'),
        ('sliting', 'P4'), ('bag making', 'P5'),
    ):
        if fragment in machine_name.lower():
            return stage
    raise ValueError(f'Unknown machine group: {machine_name}')
