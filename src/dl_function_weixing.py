from db_utils import *
def main_match_batch_single_v3_merge(input, payment_blob, sortrules, used_set, all_bill_map, back_path_list,
                                     split_cut_ratio=0.5):
    payamount = payment_blob['amount']
    org_id = payment_blob['orgId']
    bills = payment_blob['bills']
    for bill in bills:
        if bill['id'] in all_bill_map:
            bill['usableAmount'] = all_bill_map[bill['id']]['usableAmount']
        if not 'orgId' in bill:
            bill['orgId'] = payment_blob.get('orgId', '')
    bills_filtered = set_filter_bill(bills, used_set)
    for bill in bills_filtered:
        if not 'isSplit' in bill:
            bill['isSlit'] = False
        if not 'childBillFrom' in bill:
            bill['childBillFrom'] = None
        if not 'childBillTo' in bill:
            bill['childBillTo'] = None
        if not 'usableAmount' in bill:
            bill['usableAmount'] = float(bill['amount'])
        bill["usableAmount"] = float(bill["usableAmount"])
    is_back_path = False
    for sort_blob in sortrules:
        propertiesKey = int(sort_blob['propertiesKey'])

        if propertiesKey == 3:
            propertiesValue = int(sort_blob['propertiesValue'])
            if propertiesValue == 2:
                is_back_path = True

    fuyu_sort_num_v2(bills_filtered, is_back_path, org_id, back_path_list, sort_level_blob=input.sortRules,
                     payment=payamount)
    tmp_all = sorted(bills_filtered, key=lambda a: a['fu_num'])
    # todo 这里严格按照fu_num 来进行排序了

    is_set = is_set_preorder(tmp_all)  # todo 判断是否设置了优先级

    payamount_def, cut_ratio = define_payamount(payamount, conf.COMPUTE_MAX, 0)

    id2amount_map, new_bill_list, is_best = wrap_bills_v3_fenduan(tmp_all, input.sortmode, cut_ratio, '0')

    if len(new_bill_list) == 0:
        schemes_step2 = {
            'payment_order_id': payment_blob['id'],
            'payamount': round(payamount, 2),
            'leftpayamount': round(payamount, 2),
            'billVos': [],
            'residual': input.residual,
            'minSplitAmount': input.minSplitAmount
        }
        return schemes_step2, False
    else:
        resl = input.residual
        if input.residual >= 214748364:
            resl = 214748364
        if is_set:
            new_bill_list = sorted(new_bill_list, key=lambda a: a.fu_number)
        else:
            new_bill_list = sorted(new_bill_list, key=lambda a: a.amount)
        new_bill_list = new_bill_list[-1000:]
        st = db.db_process_v4(new_bill_list, int(payamount_def), int(resl), is_best, payamount,
                              input.billCanSelectedNum, int(0))

        if st == []:
            st = TmpReturn()
        else:
            st = [kkl for kkl in st if
                  (payamount - kkl.amount_sum < resl + conf.EPS and len(kkl.detail) <= input.billCanSelectedNum)]

            # todo 这边可以选择策略
            # if is_set:
            #     st = sorted(st, key=lambda k: k.fu_number_sum)
            # else:
            #     st = sorted(st, key=lambda k: len(k.detail), reverse=True)
            st = sorted(st, key=lambda k: k.amount_sum)
            if st == []:
                st = TmpReturn()
            else:
                st = st[-1]

        # todo 省去尾差
        if payamount - st.amount_sum < resl + conf.EPS:
            res_bill = []
            for bill_i in st.detail:
                used_set.add(bill_i.id)
                tmp = {'id': bill_i.id, 'useAmount': round(bill_i.raw_amount, 2), 'childBillFrom': None,
                       'childBillTo': None}
                res_bill.append(tmp)
            if len(res_bill) > 0:
                schemes_step2 = {
                    'payment_order_id': payment_blob['id'],
                    'payamount': round(payamount, 2),
                    'leftpayamount': round(payamount - st.amount_sum, 2),
                    'billVos': res_bill,
                    'residual': input.residual,
                    'minSplitAmount': input.minSplitAmount
                }

                update_map_all(schemes_step2['billVos'], all_bill_map, used_set, is_pre_split=input.isPreresolution)

                return schemes_step2, True
            else:
                pass

        BILL_STACK = bill_stack()
        tmp_all = sorted(tmp_all, key=lambda a: a['fu_num'], reverse=True)
        now_bills = tmp_all
        next_bills = []
        iter_num = 0
        iter_epoch = 0
        max_epoch = 20
        max_iter_num = min(1000000, (max_epoch + 5) * len(tmp_all))
        iis = payamount
        is_hard = False
        res_stack_list = []
        record_amount_number = 0
        action_residual = 0
        while True:
            if iter_epoch > max_epoch - 8:
                split_cut_ratio = 0
                # now_bills = sorted(now_bills, key=lambda a: a['fu_num'], reverse=True)
            if iter_num >= max_iter_num:
                break
            if iter_epoch > max_epoch:
                break
            if iter_epoch > max_epoch - 1:
                action_residual = resl
            for i in range(len(now_bills)):
                if abs(iis - BILL_STACK.num_sum) < conf.EPS:
                    break
                iter_num += 1
                bill_i = now_bills[i]
                if iis - BILL_STACK.num_sum - conf.EPS < bill_i['usableAmount'] < iis - BILL_STACK.num_sum + conf.EPS:
                    BILL_STACK.push(bill_i)
                    break
                if bill_i['usableAmount'] < iis - BILL_STACK.num_sum - conf.EPS + action_residual:
                    if bill_i['usableAmount'] < iis - BILL_STACK.num_sum - conf.EPS:
                        if len(BILL_STACK.list) < input.billCanSelectedNum - 1:
                            BILL_STACK.push(bill_i)
                        else:
                            next_bills.append(bill_i)
                            continue
                    else:
                        if bill_i['isSplit'] == 0:
                            next_bills.append(bill_i)
                        else:
                            ttl1 = iis - BILL_STACK.num_sum >= input.minNeedSpiltAmount - conf.EPS
                            ttl2 = bill_i['usableAmount'] - (iis - BILL_STACK.num_sum) > input.minSplitAmount - conf.EPS
                            if ttl1 and ttl2:
                                BILL_STACK.push(bill_i, iis-BILL_STACK.num_sum)
                            else:
                                next_bills.append(bill_i)

                else:
                    if bill_i['usableAmount'] > iis - BILL_STACK.num_sum + conf.EPS:
                        if bill_i['isSplit'] == '0':
                            next_bills.append(bill_i)
                            continue
                        if iis - BILL_STACK.num_sum < bill_i['usableAmount'] * split_cut_ratio - conf.EPS:
                            next_bills.append(bill_i)
                            continue
                        else:
                            ttl1 = iis - BILL_STACK.num_sum >= input.minNeedSpiltAmount - conf.EPS
                            ttl2 = bill_i['usableAmount'] - (iis - BILL_STACK.num_sum) > input.minSplitAmount - conf.EPS
                            if iis - BILL_STACK.num_sum >= input.minNeedSpiltAmount - conf.EPS and bill_i[
                                'usableAmount'] - (iis - BILL_STACK.num_sum) > input.minSplitAmount - conf.EPS:
                                BILL_STACK.push(bill_i, iis - BILL_STACK.num_sum)
                            else:
                                next_bills.append(bill_i)

            iter_epoch += 1
            if iis - conf.EPS < BILL_STACK.num_sum < iis + conf.EPS:
                break
            else:
                if (iis - BILL_STACK.num_sum) < input.residual + conf.EPS and BILL_STACK.num_sum > record_amount_number:
                    res_stack_list.append(copy.deepcopy(BILL_STACK))
                    record_amount_number = BILL_STACK.num_sum
                if BILL_STACK.last_epoch_num == -1:
                    if len(BILL_STACK.list) > 0:
                        bill_pop = BILL_STACK.pop()
                        next_bills.append(bill_pop)
                        BILL_STACK.last_epoch_num = len(BILL_STACK.list)
                else:
                    need_pop_num = len(BILL_STACK.list) - BILL_STACK.last_epoch_num + 1
                    for uk in range(need_pop_num):
                        if len(BILL_STACK.list) > 0:
                            bill_pop = BILL_STACK.pop()
                            next_bills.append(bill_pop)
                    BILL_STACK.last_epoch_num = len(BILL_STACK.list)

            now_bills = copy.deepcopy(next_bills)
            next_bills = []
            if max_epoch - 5 > iter_epoch > max_epoch - 8:
                now_bills = sorted(now_bills, key=lambda key: key['fu_num'], reverse=True)  # todo 这里不能进行排序
            else:
                pass
        res = []
        for bill_i in BILL_STACK.list:
            tmp = {'id': bill_i['id'], 'useAmount': round(bill_i['tmp_use'], 2), 'childBillFrom': None,
                   'childBillTo': None}
            res.append(tmp)
        schemes_step2 = {
            'payment_order_id': payment_blob['id'],
            'payamount': payamount,
            'leftpayamount': round(iis - BILL_STACK.num_sum, 2),
            'billVos': res,
            'residual': input.residual,
            'minSplitAmount': input.minSplitAmount
        }
        at = is_success(schemes_step2, input.residual, input.billCanSelectedNum)
        if at:
            update_map_all(schemes_step2['billVos'], all_bill_map, used_set, is_pre_split=input.isPreresolution)
        return schemes_step2, at


def main_match_batch_single_v3_split(input, payment_blob, sortrules, used_set, all_bill_map, back_path_list, bill_can_num, split_cut_ratio=0.5):
    payamount = payment_blob['amount']
    org_id = payment_blob['orgId']
    bills = payment_blob['bills']
    for bill in bills:
        if bill['id'] in all_bill_map:
            bill['usableAmount'] = all_bill_map[bill['id']]['usableAmount']
        if not 'orgId' in bill:
            bill['orgId'] = payment_blob.get('orgId', '')
    bills_filtered = set_filter_bill(bills, used_set)
    for bill in bills_filtered:
        if not 'isSplit' in bill:
            bill['isSlit'] = False
        if not 'childBillFrom' in bill:
            bill['childBillFrom'] = None
        if not 'childBillTo' in bill:
            bill['childBillTo'] = None
        if not 'usableAmount' in bill:
            bill['usableAmount'] = float(bill['amount'])
        bill["usableAmount"] = float(bill["usableAmount"])
    is_back_path = False
    for sort_blob in sortrules:
        propertiesKey = int(sort_blob['propertiesKey'])

        if propertiesKey == 3:
            propertiesValue = int(sort_blob['propertiesValue'])
            if propertiesValue == 2:
                is_back_path = True

    fuyu_sort_num_v2(bills_filtered, is_back_path, org_id, back_path_list, sort_level_blob=input.sortRules, payment=payamount)
    tmp_all = sorted(bills_filtered, key=lambda a: a['fu_num'], reverse=True)
    #todo 这里严格按照fu_num 来进行排序了

    BILL_STACK = bill_stack()

    now_bills = tmp_all
    next_bills = []
    iter_num = 0
    iter_epoch = 0
    max_epoch = 120
    max_iter_num = min(1000000, (max_epoch+5) * len(tmp_all))
    iis = payamount

    res_stack_list = []
    record_amount_number = 0
    # record
    action_residual = 0
    while True:
        if iter_num >= max_iter_num:
            break
        if iter_epoch > max_epoch:
            break
        # if iter_epoch > max_epoch//2:
        #卫星石化的接口去除1/2限制
        split_cut_ratio = 0
            # now_bills = sorted(now_bills, key= lambda a: a['fu_num'])
        if iter_epoch > max_epoch//2:      #这边也就是有限进行整票匹配
            action_residual = input.residual
        for i in range(len(now_bills)):
            if abs(iis - BILL_STACK.num_sum) < conf.EPS:
                break
            iter_num += 1
            bill_i = now_bills[i]
            if iter_epoch <= max_epoch // 2:
                if bill_i['usableAmount'] > iis - BILL_STACK.num_sum:    # todo
                    next_bills.append(bill_i)
                    continue
            else:
                pjk = 1
            if action_residual == 0:
                if iis - BILL_STACK.num_sum-conf.EPS < bill_i['usableAmount'] < iis - BILL_STACK.num_sum + conf.EPS:  # 刚好等于付款单时结束循环
                    BILL_STACK.push(bill_i)
                    break
            else:
                if iis - BILL_STACK.num_sum < action_residual+conf.EPS:
                    break
            if bill_i['usableAmount'] < iis - BILL_STACK.num_sum + conf.EPS - action_residual:    #这边加上 action_residual好像有问题
                if bill_i['usableAmount'] < iis - BILL_STACK.num_sum - conf.EPS:   #能到这个分支表明 要么严格小于 要么严格大于
                    if len(BILL_STACK.list) < bill_can_num - 1:
                        BILL_STACK.push(bill_i)
                        break
                    else:
                        if action_residual == 0:
                            next_bills.append(bill_i)
                        else:
                            if BILL_STACK.num_sum + bill_i['usableAmount'] > iis - action_residual - conf.EPS:
                                BILL_STACK.push(bill_i)
                                break
                            else:
                                next_bills.append(bill_i)
                                continue
                else:
                    if iter_epoch <= max_epoch // 2:
                        break
                    if bill_i['isSplit'] == 0:
                        next_bills.append(bill_i)
                    else:
                        ttl1 = iis - BILL_STACK.num_sum >= bill_can_num - conf.EPS   #todo 这表明 minNeedSplitAmount 表示所用的最小
                        ttl2 = bill_i['usableAmount'] - (iis - BILL_STACK.num_sum) > input.minSplitAmount - conf.EPS    # todo minSplitamount表示所剩下最小
                    if ttl1 and ttl2:
                        BILL_STACK.push(bill_i, iis - BILL_STACK.num_sum)
                        break
                    else:
                        next_bills.append(bill_i)

            else:
                if bill_i['usableAmount'] > iis -BILL_STACK.num_sum + conf.EPS:
                    if bill_i['isSplit'] == '0':
                        next_bills.append(bill_i)
                        continue
                    if iis - BILL_STACK.num_sum < bill_i['usableAmount'] * split_cut_ratio - conf.EPS:   #todo 表明所有不能超过一半
                        next_bills.append(bill_i)
                        continue
                    else:
                        ttl1 = iis - BILL_STACK.num_sum >= input.minNeedSpiltAmount - conf.EPS
                        ttl2 = bill_i['usableAmount'] - (iis - BILL_STACK.num_sum) > input.minSplitAmount - conf.EPS

                        if ttl1 and ttl2:
                            BILL_STACK.push(bill_i, iis - BILL_STACK.num_sum)
                        else:
                            next_bills.append(bill_i)

        iter_epoch += 1

        if iis - conf.EPS < BILL_STACK.num_sum < iis + conf.EPS or (iis - BILL_STACK.num_sum) < action_residual+conf.EPS:
            break
        else:
            if (iis - BILL_STACK.num_sum) < input.residual + conf.EPS and BILL_STACK.num_sum > record_amount_number:  # 这个参数的目前表示取最大的票据张数
                res_stack_list.append(copy.deepcopy(BILL_STACK))
                record_amount_number = BILL_STACK.num_sum
            # if BILL_STACK.last_epoch_num == -1:  # todo 记录上一个epoch大小  卫星石化回退不能进行
            #     if len(BILL_STACK.list) > 0:
            #         bill_pop = BILL_STACK.pop()
            #         next_bills.append(bill_pop)
            #         BILL_STACK.last_epoch_num = len(BILL_STACK.list)
            # else:
            #     need_pop_num = len(BILL_STACK.list) - BILL_STACK.last_epoch_num + 1
            #     for uk in range(need_pop_num):
            #         if len(BILL_STACK.list) > 0:
            #             bill_pop = BILL_STACK.pop()
            #             next_bills.append(bill_pop)
            #     BILL_STACK.last_epoch_num = len(BILL_STACK.list)

        set_stack = set()
        for pp_bill in BILL_STACK.list:
            set_stack.add(pp_bill['id'])
        next_bills = []
        for pp_bil_i in tmp_all:
            if pp_bil_i['id'] in set_stack:
                continue
            else:
                next_bills.append(pp_bil_i)
        if iter_epoch <= max_epoch // 2 + 5:
            fuyu_sort_num_v2(next_bills, is_back_path, org_id, back_path_list, sort_level_blob=input.sortRules, payment=iis-BILL_STACK.num_sum)
            next_bills = sorted(next_bills, key=lambda a: a['fu_num'], reverse=True)
        now_bills = copy.deepcopy(next_bills)
        next_bills = []
        if max_epoch-5 > iter_epoch > max_epoch-8:
            now_bills = sorted(now_bills, key=lambda key: key['fu_num'], reverse=True)#todo 这里不能进行排序
        else:
            pass


    res = []



    for bill_i in BILL_STACK.list:
        tmp = {'id': bill_i['id'], 'useAmount': round(bill_i['tmp_use'], 2), 'childBillFrom': None,
               'childBillTo': None}
        res.append(tmp)



    schemes_step2 = {
        'payment_order_id': payment_blob['id'],
        'payamount': payamount,
        'leftpayamount': round(payamount - BILL_STACK.num_sum, 2),
        'billVos': res,
        'residual': input.residual,
        'minSplitAmount': input.minSplitAmount
    }

    at = is_success(schemes_step2, input.residual, bill_can_num)
    if at:
        update_map_all(schemes_step2['billVos'], all_bill_map, used_set, input.isPreresolution)
        return schemes_step2, at
    else:
        schemes_step2 = {
            'payment_order_id': payment_blob['id'],
            'payamount': round(payamount, 2),
            'leftpayamount': round(payamount, 2),
            'billVos': [],
            'residual': input.residual,
            'minSplitAmount': input.minSplitAmount
        }
        return schemes_step2, at



def main_match_batch_single_v3_split_back(input, payment_blob, sortrules, used_set, all_bill_map, back_path_list, split_cut_ratio=0.5):
    payamount = payment_blob['amount']
    org_id = payment_blob['orgId']
    bills = payment_blob['bills']
    for bill in bills:
        if bill['id'] in all_bill_map:
            bill['usableAmount'] = all_bill_map[bill['id']]['usableAmount']
        if not 'orgId' in bill:
            bill['orgId'] = payment_blob.get('orgId', '')
    bills_filtered = set_filter_bill(bills, used_set)
    for bill in bills_filtered:
        if not 'isSplit' in bill:
            bill['isSlit'] = False
        if not 'childBillFrom' in bill:
            bill['childBillFrom'] = None
        if not 'childBillTo' in bill:
            bill['childBillTo'] = None
        if not 'usableAmount' in bill:
            bill['usableAmount'] = float(bill['amount'])
        bill["usableAmount"] = float(bill["usableAmount"])
    is_back_path = False
    for sort_blob in sortrules:
        propertiesKey = int(sort_blob['propertiesKey'])

        if propertiesKey == 3:
            propertiesValue = int(sort_blob['propertiesValue'])
            if propertiesValue == 2:
                is_back_path = True

    fuyu_sort_num_v2(bills_filtered, is_back_path, org_id, back_path_list, sort_level_blob=input.sortRules, payment=payamount)
    tmp_all = sorted(bills_filtered, key=lambda a: a['fu_num'], reverse=True)
    #todo 这里严格按照fu_num 来进行排序了

    BILL_STACK = bill_stack()

    now_bills = tmp_all
    next_bills = []
    iter_num = 0
    iter_epoch = 0
    max_epoch = 40
    max_iter_num = min(1000000, (max_epoch+5) * len(tmp_all))
    iis = payamount

    res_stack_list = []
    record_amount_number = 0
    # record
    action_residual = 0
    while True:
        if iter_num >= max_iter_num:
            break
        if iter_epoch > max_epoch:
            break
        if iter_epoch > max_epoch//2:
            split_cut_ratio = 0
            # now_bills = sorted(now_bills, key= lambda a: a['fu_num'])
        if iter_epoch > max_epoch//2:
            action_residual = input.residual
        for i in range(len(now_bills)):
            if abs(iis - BILL_STACK.num_sum) < conf.EPS:
                break
            iter_num += 1
            bill_i = now_bills[i]
            if iis - BILL_STACK.num_sum-conf.EPS < bill_i['usableAmount'] < iis - BILL_STACK.num_sum + conf.EPS:  # 刚好等于付款单时结束循环
                BILL_STACK.push(bill_i)
                break
            if bill_i['usableAmount'] < iis - BILL_STACK.num_sum - conf.EPS + action_residual:    #这边加上 action_residual好像有问题
                if bill_i['usableAmount'] < iis - BILL_STACK.num_sum - conf.EPS:
                    if len(BILL_STACK.list) < input.billCanSelectedNum - 1:
                        BILL_STACK.push(bill_i)
                    else:
                        next_bills.append(bill_i)
                        continue
                else:
                    if bill_i['isSplit'] == 0:
                        next_bills.append(bill_i)
                    else:
                        ttl1 = iis - BILL_STACK.num_sum >= input.minNeedSpiltAmount - conf.EPS
                        ttl2 = bill_i['usableAmount'] - (iis - BILL_STACK.num_sum) > input.minSplitAmount - conf.EPS
                    if ttl1 and ttl2:
                        BILL_STACK.push(bill_i, iis - BILL_STACK.num_sum)
                    else:
                        next_bills.append(bill_i)

            else:
                if bill_i['usableAmount'] > iis -BILL_STACK.num_sum + conf.EPS:
                    if bill_i['isSplit'] == '0':
                        next_bills.append(bill_i)
                        continue
                    if iis - BILL_STACK.num_sum < bill_i['usableAmount'] * split_cut_ratio - conf.EPS:
                        next_bills.append(bill_i)
                        continue
                    else:
                        ttl1 = iis - BILL_STACK.num_sum >= input.minNeedSpiltAmount - conf.EPS
                        ttl2 = bill_i['usableAmount'] - (iis - BILL_STACK.num_sum) > input.minSplitAmount - conf.EPS

                        if iis - BILL_STACK.num_sum >= input.minNeedSpiltAmount - conf.EPS and bill_i['usableAmount'] - (iis - BILL_STACK.num_sum) > input.minSplitAmount - conf.EPS:
                            BILL_STACK.push(bill_i, iis - BILL_STACK.num_sum)
                        else:
                            next_bills.append(bill_i)

        iter_epoch += 1
        if iis - conf.EPS < BILL_STACK.num_sum < iis + conf.EPS or (iis - BILL_STACK.num_sum) < action_residual+conf.EPS :
            break
        else:
            if (iis - BILL_STACK.num_sum) < input.residual+conf.EPS and BILL_STACK.num_sum > record_amount_number:   #这个参数的目前表示取最大的
                res_stack_list.append(copy.deepcopy(BILL_STACK))
                record_amount_number = BILL_STACK.num_sum
            if BILL_STACK.last_epoch_num == -1:     #todo 记录上一个epoch大小
                if len(BILL_STACK.list) > 0:
                    bill_pop = BILL_STACK.pop()
                    next_bills.append(bill_pop)
                    BILL_STACK.last_epoch_num = len(BILL_STACK.list)
            else:
                need_pop_num = len(BILL_STACK.list) - BILL_STACK.last_epoch_num + 1
                for uk in range(need_pop_num):
                    if len(BILL_STACK.list) > 0:
                        bill_pop = BILL_STACK.pop()
                        next_bills.append(bill_pop)
                BILL_STACK.last_epoch_num = len(BILL_STACK.list)

        now_bills = copy.deepcopy(next_bills)
        next_bills = []
        if max_epoch-5 > iter_epoch > max_epoch-8:
            now_bills = sorted(now_bills, key=lambda key: key['fu_num'], reverse=True)#todo 这里不能进行排序
        else:
            pass


    res = []



    for bill_i in BILL_STACK.list:
        tmp = {'id': bill_i['id'], 'useAmount': round(bill_i['tmp_use'], 2), 'childBillFrom': None,
               'childBillTo': None}
        res.append(tmp)



    schemes_step2 = {
        'payment_order_id': payment_blob['id'],
        'payamount': payamount,
        'leftpayamount': round(payamount - BILL_STACK.num_sum, 2),
        'billVos': res,
        'residual': input.residual,
        'minSplitAmount': input.minSplitAmount
    }

    at = is_success(schemes_step2, input.residual, input.billCanSelectedNum)
    if at:
        update_map_all(schemes_step2['billVos'], all_bill_map, used_set, input.isPreresolution)
    return schemes_step2, at


def main_match_batch_single_v3_no_split(input, payment_blob, sortrules, used_set, all_bill_map, back_path_list):
    payamount = payment_blob['amount']
    org_id = payment_blob['orgId']
    bills = payment_blob['bills']
    for bill in bills:
        if bill['id'] in all_bill_map:
            bill['usableAmount'] = all_bill_map[bill['id']]['usableAmount']
        if not 'orgId' in bill:
            bill['orgId'] = payment_blob.get('orgId', '')
    bills_filtered = set_filter_bill(bills, used_set)
    for bill in bills_filtered:
        if not 'isSplit' in bill:
            bill['isSlit'] = False
        if not 'childBillFrom' in bill:
            bill['childBillFrom'] = None
        if not 'childBillTo' in bill:
            bill['childBillTo'] = None
        if not 'usableAmount' in bill:
            bill['usableAmount'] = float(bill['amount'])
        bill["usableAmount"] = float(bill["usableAmount"])
    is_back_path = False
    for sort_blob in sortrules:
        propertiesKey = int(sort_blob['propertiesKey'])

        if propertiesKey == 3:
            propertiesValue = int(sort_blob['propertiesValue'])
            if propertiesValue==2:

                is_back_path = True

    fuyu_sort_num_v2(bills_filtered, is_back_path, org_id, back_path_list, sort_level_blob=input.sortRules, payment=payamount)
    tmp_all = sorted(bills_filtered, key=lambda a: a['fu_num'])
    #todo 这里严格按照fu_num 来进行排序了

    is_set = is_set_preorder(tmp_all)    #todo 判断是否设置了优先级

    payamount_def, cut_ratio = define_payamount(payamount, conf.COMPUTE_MAX, 0)

    id2amount_map, new_bill_list, is_best = wrap_bills_v3_fenduan(tmp_all, input.sortmode, cut_ratio, '0')

    new_bill_list = new_bill_list[-1000:]

    if len(new_bill_list) == 0:
        schemes_step2 = {
            'payment_order_id': payment_blob['id'],
            'payamount': round(payamount, 2),
            'leftpayamount': round(payamount, 2),
            'billVos': [],
            'residual': input.residual,
            'minSplitAmount': input.minSplitAmount
        }
        return schemes_step2, False
    else:
        resl = input.residual
        if input.residual >= 214748364:
            resl = 214748364
        if is_set:
            new_bill_list = sorted(new_bill_list, key=lambda a: a.fu_number)
        else:
            new_bill_list = sorted(new_bill_list, key=lambda a: a.amount)
        st = db.db_process_v4(new_bill_list, int(payamount_def), int(resl), is_best, payamount, input.billCanSelectedNum, int(0))
        # st = db.db_process_v4(new_bill_list, int(payamount_def), int(resl), is_best, payamount,
        #                       5, int(0))
        # fw = open('/mnt/e/项目/配票/测试日志/debug/aa4.txt', 'w')
        # for j_bill in new_bill_list:
        #     j_tmp = '{}\t{}\t{}\t{}\n'.format(j_bill.id, j_bill.amount, j_bill.raw_amount, j_bill.fu_number)
        #     fw.write(j_tmp)
        # fw.flush()
        if st == []:
            st = TmpReturn()
        else:
            st = [kkl for kkl in st if (payamount - kkl.amount_sum < resl+conf.EPS and len(kkl.detail) <= input.billCanSelectedNum)]

            #todo 这边可以选择策略
            # if is_set:
            #     st = sorted(st, key=lambda k: k.fu_number_sum)
            # else:
            st = sorted(st, key=lambda k: payamount - k.amount_sum, reverse=True)
            if st == []:
                st = TmpReturn()
            else:
                st = st[-1]

        schemes_step2 = {
            'payment_order_id': payment_blob['id'],
            'payamount': round(payamount, 2),
            'leftpayamount': round(payamount - st.amount_sum, 2),
            'billVos': [p.id for p in st.detail],
            'residual': input.residual,
            'minSplitAmount': input.minSplitAmount
        }
        wrapped_bill_res = wrap_used_bill_no_split(schemes_step2['billVos'], all_bill_map)

        schemes_step2['billVos'] = wrapped_bill_res

    at = is_success(schemes_step2, input.residual, input.billCanSelectedNum)
    if at:
        for bill_i in schemes_step2['billVos']:
            used_set.add(bill_i['id'])
    return schemes_step2, at