"""GB multi-output preassessment, with named workbook and official FAQ provenance."""
from decimal import Decimal, ROUND_HALF_EVEN
import math

CN_PREFIX='cn_gb20943_2025_grade'
CN_MULTI_POLICY={
    'revision':'gb20943-multioutput-workbook-1',
    'basis':'user_reference_workbook_with_official_faq_crosscheck',
    'document':'研发参考表 A',
    'sheet':'多口PD或多路输出',
    'cells':['A8','A15:J39'],
    'official_faq':'https://www.cnis.ac.cn/ynbm/zhfy/kydt/202610/t20261021_63947.html',
    'official_faq_items':[2,3,5,7],
    'method':'B.1 proportional nameplate power allocation; lowest voltage supporting allocated power; B.2 single-port full-total-power if applicable',
    'limitation':'Final Annex B full-text verification remains separate; reference-workbook engineering comparison, not certification.'
}


def cn_multi_limits(power,grade):
    if not 0<power<=500:
        raise ValueError('国内多路外部电源适用整机功率范围为0至500W')
    if power<=1:
        efficiency=.497*power+.067
    elif power<=49:
        a,b,c={1:(.0792,-.0008,.635),2:(.0802,-.0007,.605),3:(.075,0,.561)}[grade]
        efficiency=a*math.log(power)+b*power+c
    else:
        efficiency={1:.905,2:.885,3:.860}[grade]
    efficiency=float(Decimal(str(efficiency)).quantize(Decimal('.001'),rounding=ROUND_HALF_EVEN))
    no_load={1:.05 if power<=49 else .075,2:.075 if power<=49 else .125,3:.3}[grade]
    return efficiency*100,no_load,.93 if grade==1 and power>=75 else None


def cn_combinations(product):
    """Generate mandatory workbook combinations only from complete declared profiles."""
    from .energy_multiport import positive,MAX_PORT_CURRENT_A,MAX_PORT_POWER_W
    profiles={}
    for port in product['ports']:
        rows=port.get('output_profiles')
        if port.get('output_type')=='fixed' and rows is None:
            rows=[dict(voltage=port['rated_voltage_v'],current=port['rated_current_a'])]
        if not isinstance(rows,list) or not rows:
            return []
        if port.get('output_type','adjustable') == 'adjustable' and len(rows) < 2:
            return []
        checked=[]
        for row in rows:
            if not isinstance(row,dict):
                raise ValueError('端口铭牌档位必须为对象')
            v=positive(row.get('voltage'),'铭牌档位电压无效')
            i=positive(row.get('current'),'铭牌档位电流无效')
            if v>float(port['rated_voltage_v']) or i>float(port['rated_current_a']) or i>MAX_PORT_CURRENT_A or v*i>MAX_PORT_POWER_W:
                raise ValueError('端口铭牌档位超出端口额定或台架15A/300W上限')
            if any(r['voltage']==v for r in checked):
                raise ValueError('端口铭牌电压档位重复')
            checked.append(dict(voltage=v,current=i,power=v*i))
        profiles[port['id']]=sorted(checked,key=lambda r:r['voltage'])
    total=float(product['rated_power_w'])
    maxima={pid:max(r['power'] for r in rows) for pid,rows in profiles.items()}
    if total>sum(maxima.values())+1e-9:
        raise ValueError('整机额定功率超过端口铭牌最大功率之和')
    combination=[]
    for pid,rows in profiles.items():
        allocation=total*maxima[pid]/sum(maxima.values())
        target=next(r for r in rows if r['power']+1e-9>=allocation)
        combination.append(dict(port_id=pid,voltage_v=target['voltage'],current_a=allocation/target['voltage']))
    generated=[dict(id='cn:all',ports=combination,cn_generated=True)]
    for pid,rows in profiles.items():
        candidates=[r for r in rows if r['power']+1e-9>=total]
        if candidates:
            target=candidates[0]
            generated.append(dict(id='cn:single:'+pid,ports=[dict(port_id=pid,voltage_v=target['voltage'],current_a=total/target['voltage'])],cn_generated=True))
    return generated


def assess_cn_multiport(sid,plan,measured,complete):
    from .energy_efficiency import _check,_status
    child=dict(standard_id=sid,status='incomplete',threshold_status='incomplete',compliance_status='not_assessed',checks=[],source_policy=plan.get('cn_multiport_policy'))
    power=float(plan['product']['rated_power_w'])
    if power>500 or any(float(p['rated_voltage_v'])>60 for p in plan['product']['ports']):
        child.update(status='not_applicable',threshold_status='not_applicable',reason='超过GB表4外部电源适用功率500W或直流输出60V范围')
        return child
    if not plan.get('cn_combination_ids'):
        child['reason']='缺少各可调端口完整铭牌输出档位，不能生成B.1最小电压分配和B.2单口组合'
        return child
    ports={p['id']:p for p in plan['product']['ports']}
    if any(p.get('measurement_point') not in ('port','usb_receptacle','cable_end') or not isinstance(p.get('output_cable_supplied'),bool) for p in ports.values()):
        child['reason']='缺少逐口测量位置与配线声明，无法确定GB线损修正'
        return child
    if any(p['measurement_point'] in ('port','usb_receptacle') and p['output_cable_supplied'] for p in ports.values()):
        child['reason']='国内配线成品应在线末端测量，端口测量不能省略成品线损'
        return child
    if any(p['measurement_point']=='cable_end' and not p['output_cable_supplied'] for p in ports.values()):
        child['reason']='国内不配线产品须明确规定参考线或采用端口参考线损，当前线末端信息不足'
        return child
    efficiency_limit,no_load_limit,pf_limit=cn_multi_limits(power,int(sid[-1]))
    for cid in plan['cn_combination_ids']:
        points=[p for p in plan['points'] if p['measurement_kind']=='active' and p['ac_v']==220 and p['ac_f']==50 and cid in p['combination_ids']]
        efficiencies=[]
        for point in points:
            value=measured.get(point['point_id'])
            if not value:
                continue
            pout=value['pout']
            for channel in value['ports']:
                port=ports[channel['port_id']]
                if port['measurement_point'] in ('port','usb_receptacle') and not port['output_cable_supplied']:
                    rated=float(port['rated_current_a'])
                    resistance=.170 if rated<=3 else .110 if rated<=6 else .750/rated
                    pout-=channel['current']**2*resistance
            efficiencies.append(max(0,pout)/value['pin']*100)
            if point['load_percent']==100 and pf_limit is not None:
                child['checks'].append(_check('pf:'+cid,'国内多口'+cid+'额定状态PF',value['pf'],pf_limit,''))
        average=sum(efficiencies)/4 if len(efficiencies)==4 else None
        child['checks'].append(_check('avg:'+cid,'国内多口'+cid+'四点平均效率',average,efficiency_limit,'%'))
        if pf_limit is not None and not any(c['id']=='pf:'+cid for c in child['checks']):
            child['checks'].append(_check('pf:'+cid,'国内多口'+cid+'额定状态PF',None,pf_limit,''))
    for point in plan['points']:
        if point['measurement_kind']=='no_load' and point['ac_v']==220 and point['ac_f']==50:
            child['checks'].append(_check('no_load','国内整机全端口空载',measured.get(point['point_id'],{}).get('pin'),no_load_limit,'W','<='))
    child['status']=child['threshold_status']=_status(child['checks']) if complete else 'incomplete'
    child['reason']='用户参考表多口PD页/表4研发门限比对；CNIS问答2/3交叉核验分类与B.2；正式附录B全文及完整方法另行核验，不作认证结论'
    return child
