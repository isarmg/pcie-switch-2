"""Panther Lake H484 logical allocations. No CPU balls or end-to-end signoff."""
CPU = 'Intel Core Ultra 9 386H'
SKU = 'https://www.intel.com/content/www/us/en/products/sku/245529/intel-core-ultra-9-processor-386h-18m-cache-up-to-4-90-ghz/specifications.html'
DATASHEET = 'https://cdrdv2-public.intel.com/872188/872188-002.pdf'
PKG_MAX_PRE_SMT_MM = 1.176 + .090
RAM = dict(technology='LPDDR5X', channels_x16=8, package_refs=('U2','U3','U7','U8'),
           bits_per_package=32, package_density_Gbit=192, packages=4,
           ranks_per_subchannel=2, package_ball_count=315, target_GiB=96,
           supplier_part_number=None, firmware_training_verified=False)
# Intel 872188-002 Fig. 21, non-reversed links. D is 2 x4 roots with lanes 0/1 in each routed to the drive.
ROOT_PORTS = {"L1":1, "R1":5, "L2":9, "R2":10, "L3":11, "R3":12}
PORTS = {
    'L1': ('A',4,(1,2,3,4),4),
    'R1': ('B',4,(1,2,3,4),4),
    'L2': ('C',5,(1,2),2),
    'R2': ('C',5,(3,4),2),
    'L3': ('D',5,(1,2,3,4),2),
    'R3': ('D',5,(5,6,7,8),2),
}
MODES={'A':(4, (4,)), 'B':(4, (4,)), 'C':(5, (2,2)), 'D':(5, (4,4))}

def validate(ports=PORTS, memory=RAM, use_native_gbe=False):
    if use_native_gbe:
        raise ValueError('GbE conflicts with controller A x4 (shared Flex I/O lane 3)')
    if set(ports) != {'L1','L2','L3','R1','R2','R3'}:
        raise ValueError('Exactly six drive positions are required')
    active={}
    seen=set()
    for slot,(group,gen,lanes,trained) in ports.items():
        if group not in MODES or gen != MODES[group][0] or trained != {4:4,5:2}[gen]:
            raise ValueError(f'Invalid generation or target width: {slot}')
        symbols=tuple(f'{group}{i}' for i in lanes)
        if seen.intersection(symbols):
            raise ValueError(f'Overlapping lane groups: {slot}')
        seen.update(symbols)
        active[slot]={'controller':group,'generation':gen,'root_group':symbols,
                      'root_config_width':len(lanes),'target_width':trained,
                      'root_port':ROOT_PORTS[slot],'wire_lane_subset':symbols[:trained]}
    for group,(_,widths) in MODES.items():
        pos=1
        groups=[]
        for width in widths:
            groups.append(tuple(range(pos,pos+width)))
            pos+=width
        if sorted(row[2] for row in ports.values() if row[0]==group)!=groups:
            raise ValueError(f'Invalid bifurcation: {group}')
    if (len(seen),sum(v['target_width'] for v in active.values())) != (20,16):
        raise ValueError('Invalid 386H lane budget')
    if (memory['packages'],memory['bits_per_package'],memory['package_density_Gbit'],
        memory['ranks_per_subchannel'],memory['package_ball_count'],
        memory['target_GiB'],memory['channels_x16']) != (4,32,192,2,315,96,8):
        raise ValueError('Not the four-package Intel 96 GB reference topology')
    return active

if __name__ == '__main__':
    import json
    print(json.dumps({'cpu':CPU,'sku_source':SKU,'datasheet_source':DATASHEET,
                      'package':'FCBGA2540','memory':RAM,'slot_targets':validate(),
                      'processor_lanes':20,'negotiated_lane_target':16,
                      'native_gbe':False,'pcie_switch':None,'ballout_verified':False,
                      'production_ready':False},indent=2))
