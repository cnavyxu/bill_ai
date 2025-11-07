#include <string>
#include <pybind11/stl.h>
#include <algorithm>
//#include <pybind11/pybind11.h>
#include<iostream>
#include <omp.h>
double EPS=0.001;
using namespace std;
struct bill_element{
    int amount;
    double raw_amount = 0.0;
    string id_;
    double fu_number = 0.0;

    bill_element(string n, int m){
        this->id_ = n;
        this->amount = m;
    }

    bill_element(string n, int m, double t){
        this->id_ = n;
        this->amount = m;
        this->raw_amount = t;
    }
    bill_element(string n, int m, double t, double f){
        this->id_ = n;
        this->amount = m;
        this->raw_amount = t;
        this->fu_number = f;
    }

};






struct db_return{
    double amount_sum;
    vector<bill_element> detail;
    double fu_number_sum = 0;
    db_return(double sum, vector<bill_element> detail){
        this->amount_sum = sum;
        this->detail = detail;
    }
    db_return(double sum, vector<bill_element> detail, double fu_number_sum){
        this->amount_sum = sum;
        this->detail = detail;
        this->fu_number_sum = fu_number_sum;
    }
    db_return(){}
};



vector<bill_element*> road_search(const bool *path, int end_ind, size_t cap, vector<bill_element>& input, int max_cap){
    vector<bill_element*> res;
    while(end_ind>=0){
        if(path[end_ind*max_cap+cap]){
            res.push_back(&input[end_ind]);
            cap -= input[end_ind].amount;
        }
        end_ind--;
    }
    return res;
}

double compute_target_pay(vector<bill_element*> & in){
    double sum = 0;
    for(auto p : in){
        sum += p->raw_amount;
    }
    return sum;
}


double compute_max_pay(vector<bill_element*> & in){
    double sum = 0;
    for(auto p : in){
        if(p->raw_amount>sum){
            sum = p->raw_amount;
        }
    }
    return sum;
}


db_return db_process_v2(vector<bill_element>& input, int cap, int residule, bool best, double fl_cap, int offset=0){

    db_return res;
    int n = input.size();
    int max_iter = n+15;
    float ratio = fl_cap/double(cap);
    int f_num = cap+1+max_iter;   // todo 这里这么写应该是针对每个bill的amount 取 floor
//    bool path[n][cap+1+max_iter];
    bool *path = new bool[n*f_num];
    memset(path, 0, n*f_num);
//    vector<vector<bool>> path(n, vector<bool>(cap+1+max_iter));
    int* f =  new int[cap+1+max_iter];
    memset(f, 0, (cap+1+max_iter)*sizeof(int));
//    vector<int> f(cap+1+max_iter);
    double tt1 = omp_get_wtime();

    for (size_t j=0; j<cap+1+max_iter; j++){
        if(j>=input[0].amount){
            path[j]=true;
            f[j] = input[0].amount;
        }
    }


    int i;   //记录终止的状态
//    vector<int>  tmp_f(cap+1+max_iter);
    int* tmp_f = new int[f_num];
    for(i=1; i<n; i++){
//        tmp_f = f;
        memcpy(tmp_f, f, f_num*4);
        int amount_i = input[i].amount;
        omp_set_num_threads(4);
#pragma omp parallel for
        for (size_t j = cap+max_iter; j>=amount_i-1; j--){
//            tmp_r[j] = f[j-amount_i] + amount_i;
            if(f[j]<= tmp_f[j-amount_i] + amount_i){
                f[j] = tmp_f[j-amount_i] + amount_i;
                path[i*f_num+j]=true;
            }
        }
    }
    int p = n-1;
//    int p = min(i, n-1);
    if(best){
        vector<bill_element*> res_bill_list;
        double res_pay = 0;
        int this_iter = cap + max_iter;
        for(int c=0; c<max_iter+2; c++){
//            if(c%50==0){
//                cout<<"asd"<<endl;
//            }
            vector<bill_element*> tmp =  road_search(&path[0], p,  this_iter-c, input, f_num);
            double tmp_pay =  compute_target_pay(tmp);
//            double tmp_pay_max = compute_max_pay(tmp);
//            cout<<this_iter-c<<"__"<<f[this_iter-c] << "__"<<tmp_pay<< endl;
            if(tmp_pay<fl_cap+EPS&&res_pay<tmp_pay){
                res_bill_list = tmp;
                res_pay = tmp_pay;
            }
        }

        res.amount_sum = res_pay;
        vector<bill_element> new_res_bill_list;
        for(auto single_bill_addr : res_bill_list){
            new_res_bill_list.push_back(*single_bill_addr);
        }
        res.detail = new_res_bill_list;
    }
    else{
        vector<bill_element*> res_bill_list;
        double res_pay = 0;
        int ts_len = n+1;
        int residule_cut = int(residule/ratio)+1;
        int npts = 200;
        int span_iter = max(residule_cut/npts, 1);
        int span_sum = (int(residule_cut)+max_iter)/span_iter+100;  //这里要设置条件残差不能比 支付金额大
        int this_iter = cap+max_iter;
        for(int k=0; k<span_sum; k++){
            if(this_iter-span_iter*k<=0){
                break;
            }
            vector<bill_element*> tmp = road_search(&path[0], p, this_iter-span_iter*k, input, f_num);
            if(tmp.size()<ts_len){
                double tmp_pay = compute_target_pay(tmp);
//                double tmp_pay =  compute_target_pay(tmp);
//                cout<<f[this_iter-span_iter*k]<<"______"<<k<< "____" << tmp_pay <<endl;
                if(tmp_pay<=fl_cap+EPS&&(fl_cap-tmp_pay)< double(residule)+EPS){
                    res_bill_list = tmp;
                    ts_len = tmp.size();
                    res_pay = tmp_pay;
                }
            }
        }
        res.amount_sum = res_pay;
        vector<bill_element> new_res_bill_list;
        for(auto single_bill_addr : res_bill_list){
            new_res_bill_list.push_back(*single_bill_addr);
        }
        res.detail = new_res_bill_list;
    }
    delete[] path;
    delete[] f;
    delete[] tmp_f;
    return res;
}



db_return db_process_discount(vector<bill_element>& input, int cap, int residule, double fl_cap, int bill_num, int offset=0){
//    int ppps  = 0;
    db_return res;
    int n = input.size();
    int max_iter = n+15;
    float ratio = fl_cap/double(cap);
    int residule_cut = int(residule/ratio)+1;
    int f_num = cap+1+max_iter + residule_cut;   // todo 这里这么写应该是针对每个bill的amount 取 floor
//    bool path[n][cap+1+max_iter];
    bool *path = new bool[n*f_num];
    memset(path, 0, n*f_num);
//    vector<vector<bool>> path(n, vector<bool>(cap+1+max_iter));
    int* f =  new int[f_num];
//    vector<int> f(cap+1+max_iter);
    memset(f, 0, (f_num)*sizeof(int));
    for (size_t j=0; j<f_num; j++){
        if(j>=input[0].amount){
            path[j]=true;
            f[j] = input[0].amount;
        }
    }


    int i;   //记录终止的状态
    int* tmp_f = new int[f_num];
    for(i=1; i<n; i++){
//        tmp_f = f;
        memcpy(tmp_f, f, f_num*4);
        int amount_i = input[i].amount;
        omp_set_num_threads(4);
#pragma omp parallel for
        for (size_t j = f_num-1; j>=amount_i-1; j--){
//            tmp_r[j] = f[j-amount_i] + amount_i;
            if(f[j]<= tmp_f[j-amount_i] + amount_i){
                f[j] = tmp_f[j-amount_i] + amount_i;
                path[i*f_num+j]=true;
            }
        }
    }
    int p = n-1;
//    int p = min(i, n-1);
    vector<bill_element*> res_bill_list;
    double res_pay = fl_cap+residule+10;
    int ts_len = n+1;
//    int npts = 200;                //一共跳转的次数
//    int span_iter = max(residule_cut/npts, 1);
//    int span_sum = (int(residule_cut)+max_iter)/span_iter+3;  //这里要设置条件残差不能比 支付金额大
    int this_iter = cap - 5;    //
    int span_sum = f_num - this_iter;
    int span_iter = 1;
    for(int k=0; k<span_sum; k++){
        if (k<=100){
            span_iter = 1;
        }
        else if (100 < k && k<=1000){
            span_iter = 10;
        }

        else {
            span_iter = 100;
        }
        this_iter = this_iter + span_iter;
        if (this_iter>=f_num){
            if (this_iter-f_num>=101){
                break;
            }
            else{
                this_iter = f_num-1;
            }
        }
//        if(this_iter>1080000){
//            ppps = 0;
//        }
        vector<bill_element*> tmp = road_search(&path[0], p, this_iter, input, f_num);
        if(tmp.size()<=bill_num){
            double tmp_pay = compute_target_pay(tmp);
//                double tmp_pay =  compute_target_pay(tmp);
//                cout<<f[this_iter-span_iter*k]<<"______"<<k<< "____" << tmp_pay <<endl;
            if(tmp_pay+EPS>=fl_cap && abs(tmp_pay - fl_cap) < double(residule)+EPS && res_pay >= tmp_pay){
                res_bill_list = tmp;
                ts_len = tmp.size();
                res_pay = tmp_pay;
            }
        }
    }
    res.amount_sum = res_pay;
    vector<bill_element> new_res_bill_list;
    for(auto single_bill_addr : res_bill_list){
        new_res_bill_list.push_back(*single_bill_addr);
    }
    res.detail = new_res_bill_list;
    if(new_res_bill_list.size()==0){
        res.amount_sum = 0;
    }
    delete[] path;
    delete[] f;
    delete[] tmp_f;
//    double tt3 = omp_get_wtime();
//    cout<<tt2-tt1<<"******"<<tt3-tt2<<endl;
    return res;
}








map<string, db_return> batch_db_process_v2(vector<bill_element>& input, int residule, bool best,  map<string, double> &payment, map<string, double> &payment_raw, int offset=0){

    double payment_max_double = 0;
    for(auto p :payment){
        if(p.second>payment_max_double) payment_max_double = p.second;
    }
    int payment_max = int(payment_max_double)+1;
    int n = input.size();
    int max_iter = n;
    int f_num = payment_max+1+max_iter;
    vector<bill_element> detail;
//    vector<vector<bool>> path(n, vector<bool>(f_num));
    bool *path = new bool[n*f_num];
    memset(path, 0, n*f_num);


//    double tt1 = omp_get_wtime();

    int* f =  new int[payment_max+1+max_iter];
    for (int j=0; j<payment_max+1+max_iter;j++){
        if(j>=input[0].amount){
            path[j]=true;
            f[j] = input[0].amount;
        }
    }

    int i;   //记录终止的状态
    int* tmp_f = new int[f_num];
    for(i=1; i<n; i++){
//        tmp_f = f;
        memcpy(tmp_f, f, f_num*4);
        int amount_i = input[i].amount;
        omp_set_num_threads(4);
         #pragma omp parallel for
        for (size_t j = payment_max+max_iter; j>=amount_i-1; j--){
//            tmp_r[j] = f[j-amount_i] + amount_i;
            if(f[j]<= tmp_f[j-amount_i] + amount_i){
                f[j] = tmp_f[j-amount_i] + amount_i;
                path[i*f_num+j]=true;
            }
        }
    }

//    double tt2 = omp_get_wtime();

    map<string, db_return> batch_res;    //当最匹配时候可以复用path结果
    if(best){
        int p = n-1;
        for(auto tk:payment){
            int cap = int(tk.second)+1;
            double res_pay = 0;
            int this_iter = cap + max_iter;
            vector<bill_element*> res_bill_list;
            double des_pay = payment_raw[tk.first];
            for(int c=0; c<max_iter+2; c++){
                vector<bill_element*> tmp =  road_search(&path[0], p,  this_iter-c, input, f_num);
                double tmp_pay =  compute_target_pay(tmp);
                if(tmp_pay<des_pay+EPS&&res_pay<tmp_pay){
                    res_bill_list = tmp;
                    res_pay = tmp_pay;
                }
            }

            vector<bill_element> new_res_bill_list;
            for(auto single_bill_addr : res_bill_list){
                new_res_bill_list.push_back(*single_bill_addr);
            }
            db_return db_tmp = db_return(res_pay, new_res_bill_list);
            batch_res[tk.first] = db_tmp;
        }
    }
    else{
        int p = n-1;
        for(auto tk:payment){
            vector<bill_element*> res_bill_list;
            int cap = tk.second+1;
            double res_pay = 0;
            int ts_len = n+1;
            int span_iter = min(100, max(int(residule)/10, 1));
            int span_sum = (int(residule)+max_iter)/span_iter+1;

            double des_pay = payment_raw[tk.first];
//            int span_inter = residule/span_sum;
            int this_iter = cap+max_iter;
            for(int k=offset; k<span_sum; k++){
                vector<bill_element*> tmp = road_search(&path[0], p, this_iter-span_iter*k, input, f_num);
                if(tmp.size()<ts_len){
                    double tmp_pay = compute_target_pay(tmp);
                    if(tmp_pay<des_pay+EPS&&(des_pay-tmp_pay)<double(residule)){
                        res_bill_list = tmp;
                        ts_len = tmp.size();
                        res_pay = tmp_pay;
                    }
                }
            }
            vector<bill_element> new_res_bill_list;
            for(auto single_bill_addr : res_bill_list){
                new_res_bill_list.push_back(*single_bill_addr);
            }
            db_return db_tmp = db_return(res_pay, new_res_bill_list);
            batch_res[tk.first] = db_tmp;
        }
    }
//    double tt3 = omp_get_wtime();
//    cout<< tt2-tt1<<"******"<<tt3-tt2<<endl;
    delete[] path;
    delete[] tmp_f;
    delete[] f;
    return batch_res;

}



double compute_fu_number_sum(vector<bill_element> & in){
    double sum = 0;
    for(auto p : in){
        sum += p.fu_number;
    }
    return sum;
}

double compute_fu_number_sum(vector<bill_element*> & in){
    double sum = 0;
    for(auto p : in){
        sum += p->fu_number;
    }
    return sum;
}




vector<db_return> db_process_v4(vector<bill_element>& input, int cap, int residule, bool best, double fl_cap, int bill_num, int offset=0){
    vector<db_return> all_res;
    int n = input.size();
    int max_iter = n+15;
    float ratio = fl_cap/double(cap);
    int f_num = cap+1+max_iter;   // todo 这里这么写应该是针对每个bill的amount 取 floor
//    bool path[n][cap+1+max_iter];
    bool *path = new bool[n*f_num];
    memset(path, 0, n*f_num);
//    vector<vector<bool>> path(n, vector<bool>(cap+1+max_iter));
    int* f =  new int[cap+1+max_iter];
//    vector<int> f(cap+1+max_iter);
    memset(f, 0, (cap+1+max_iter)*sizeof(int));
    for (size_t j=0; j<cap+1+max_iter; j++){
        if(j>=input[0].amount){
            path[j]=true;
            f[j] = input[0].amount;
        }
    }

    int i;   //记录终止的状态
    int* tmp_f = new int[f_num];
    for(i=1; i<n; i++){
//        tmp_f = f;
        memcpy(tmp_f, f, f_num*4);
        int amount_i = input[i].amount;
        omp_set_num_threads(4);
#pragma omp parallel for
        for (size_t j = cap+max_iter; j>=amount_i-1; j--){
//            tmp_r[j] = f[j-amount_i] + amount_i;
            if(f[j]<= tmp_f[j-amount_i] + amount_i){
                f[j] = tmp_f[j-amount_i] + amount_i;
                path[i*f_num+j]=true;
            }
        }
    }
    int p = n-1;
//    int p = min(i, n-1);

    vector<bill_element*> res_bill_list;
    double res_pay = 0;
    int this_iter = cap + max_iter;
    double last_pay = 0.0;
    double last_fu_num = 0.0;
    double fu_number_i;
    int c=0;
    for(c=0; c<max_iter+10; c++){
//            if(c%50==0){
//                cout<<"asd"<<endl;
//            }
        vector<bill_element*> tmp =  road_search(&path[0], p,  this_iter-c, input, f_num);
        if (tmp.size()> bill_num){
            continue;
        }
        double tmp_pay =  compute_target_pay(tmp);
//            cout<<this_iter-c << "__"<<tmp_pay<< endl;
        if(tmp_pay<fl_cap+EPS&&(fl_cap - tmp_pay)<=double(residule)+EPS){
            fu_number_i = compute_fu_number_sum(tmp);
            if(tmp_pay-EPS<last_pay&& last_pay<tmp_pay+EPS&& last_fu_num-EPS <= fu_number_i && fu_number_i<= last_fu_num+EPS){
                continue;
            }
            res_bill_list = tmp;
            res_pay = tmp_pay;
            last_pay = res_pay;
            last_fu_num = fu_number_i;
            db_return res_i;
            res_i.amount_sum = res_pay;
            res_i.fu_number_sum = fu_number_i;
            vector<bill_element> new_res_bill_list;
            for(auto single_bill_addr : res_bill_list){
                new_res_bill_list.push_back(*single_bill_addr);
            }
            res_i.detail = new_res_bill_list;
            all_res.push_back(res_i);
        }
    }
    int num_step = 100;
    int num_span = residule/num_step;
    c = 1;
    for(int lk=1; lk<num_step; lk++){
        c = c+ lk*num_span;
        if(this_iter-c<=1)break;
        vector<bill_element*> tmp =  road_search(&path[0], p,  this_iter-c, input, f_num);
        if (tmp.size()> bill_num){
            continue;
        }
        double tmp_pay =  compute_target_pay(tmp);
//            cout<<this_iter-c << "__"<<tmp_pay<< endl;
        if(tmp_pay<fl_cap+EPS&&(fl_cap - tmp_pay)<=double(residule)+EPS){
            fu_number_i = compute_fu_number_sum(tmp);
//            && (last_fu_num-EPS <= fu_number_i && fu_number_i<= last_fu_num+EPS)
//            auto cl = tmp_pay-EPS<last_pay && last_pay<tmp_pay+EPS;
            if((tmp_pay-EPS<last_pay && last_pay<tmp_pay+EPS)&&(last_fu_num-EPS <= fu_number_i && fu_number_i<= last_fu_num+EPS)){
                continue;
            }
            res_bill_list = tmp;
            res_pay = tmp_pay;
            last_pay = res_pay;
            last_fu_num = fu_number_i;
            db_return res_i;
            res_i.amount_sum = res_pay;
            res_i.fu_number_sum = fu_number_i;
            vector<bill_element> new_res_bill_list;
            for(auto single_bill_addr : res_bill_list){
                new_res_bill_list.push_back(*single_bill_addr);
            }
            res_i.detail = new_res_bill_list;
            all_res.push_back(res_i);
        }
    }
    c = 0;
    if(all_res.size()==0){
        int num_step_end = 50000;
        int num_span_end = f_num/num_step_end;
        if (num_step_end==0){
            num_step_end=1;
        }
        for(int lk=1; lk<num_step_end; lk++){
            c = c+ lk*num_span_end;
            if(this_iter-c<=1)break;
            vector<bill_element*> tmp =  road_search(&path[0], p,  this_iter-c, input, f_num);
            if (tmp.size()> bill_num){
                continue;
            }
            double tmp_pay =  compute_target_pay(tmp);
//            cout<<this_iter-c << "__"<<tmp_pay<< endl;
            if(tmp_pay<fl_cap+EPS&&(fl_cap - tmp_pay)<=double(residule)+EPS){
                double fu_number_i = compute_fu_number_sum(tmp);
//            && (last_fu_num-EPS <= fu_number_i && fu_number_i<= last_fu_num+EPS)
//            auto cl = tmp_pay-EPS<last_pay && last_pay<tmp_pay+EPS;
                if((tmp_pay-EPS<last_pay && last_pay<tmp_pay+EPS)&&(last_fu_num-EPS <= fu_number_i && fu_number_i<= last_fu_num+EPS)){
                    continue;
                }
                res_bill_list = tmp;
                res_pay = tmp_pay;
                last_pay = res_pay;
                last_fu_num = fu_number_i;
                db_return res_i;
                res_i.amount_sum = res_pay;
                res_i.fu_number_sum = fu_number_i;
                vector<bill_element> new_res_bill_list;
                for(auto single_bill_addr : res_bill_list){
                    new_res_bill_list.push_back(*single_bill_addr);
                }
                res_i.detail = new_res_bill_list;
                all_res.push_back(res_i);
            }
        }

    }
    delete[] path;
    delete[] tmp_f;
    delete[] f;
    return all_res;

}





vector<db_return> db_process_v5(vector<bill_element>& input, int cap, int residule, bool best, double fl_cap, int bill_num, int offset=0){
    vector<db_return> all_res;
    int n = input.size();
    int max_iter = n+15;
    float ratio = fl_cap/double(cap);
    int f_num = cap+1+max_iter;   // todo 这里这么写应该是针对每个bill的amount 取 floor
//    bool path[n][cap+1+max_iter];
    bool *path = new bool[n*f_num];
    memset(path, 0, n*f_num);
//    vector<vector<bool>> path(n, vector<bool>(cap+1+max_iter));
    int* f =  new int[cap+1+max_iter];
//    vector<int> f(cap+1+max_iter);
    memset(f, 0, (cap+1+max_iter)*sizeof(int));
    for (size_t j=0; j<cap+1+max_iter; j++){
        if(j>=input[0].amount){
            path[j]=true;
            f[j] = input[0].amount;
        }
    }


    int i;   //记录终止的状态
    int* tmp_f = new int[f_num];
    for(i=1; i<n; i++){
//        tmp_f = f;
        memcpy(tmp_f, f, f_num*4);
        int amount_i = input[i].amount;
        omp_set_num_threads(4);
#pragma omp parallel for
        for (size_t j = cap+max_iter; j>=amount_i-1; j--){
//            tmp_r[j] = f[j-amount_i] + amount_i;
            if(f[j]<= tmp_f[j-amount_i] + amount_i){
                f[j] = tmp_f[j-amount_i] + amount_i;
                path[i*f_num+j]=true;
            }
        }
    }
    int p = n-1;
//    int p = min(i, n-1);

    vector<bill_element*> res_bill_list;
    double res_pay = 0;
    int this_iter = cap + max_iter;
    double last_pay = 0.0;
    double last_fu_num = 0.0;
    int c=0;
    for(c=0; c<max_iter+2; c++){
//            if(c%50==0){
//                cout<<"asd"<<endl;
//            }
        vector<bill_element*> tmp =  road_search(&path[0], p,  this_iter-c, input, f_num);
        if (tmp.size()> bill_num){
            continue;
        }
        double tmp_pay =  compute_target_pay(tmp);
//            cout<<this_iter-c << "__"<<tmp_pay<< endl;
        if(tmp_pay<fl_cap+EPS&&(fl_cap - tmp_pay)<=double(residule)+EPS){
            double fu_number_i = compute_fu_number_sum(tmp);
            if(tmp_pay-EPS<last_pay<tmp_pay+EPS&& last_fu_num-EPS <= fu_number_i <= last_fu_num+EPS){
                continue;
            }
            res_bill_list = tmp;
            res_pay = tmp_pay;
            last_pay = res_pay;
            last_fu_num = fu_number_i;
            db_return res_i;
            res_i.amount_sum = res_pay;
            vector<bill_element> new_res_bill_list;
            for(auto single_bill_addr : res_bill_list){
                new_res_bill_list.push_back(*single_bill_addr);
            }
            res_i.detail = new_res_bill_list;
            all_res.push_back(res_i);
        }
    }
    int num_step = 100;
    int num_span = residule/num_step;
    for(int lk=1; lk<num_step; lk++){
        c = c+ lk*num_span;
        if(this_iter-c<=1)break;
        vector<bill_element*> tmp =  road_search(&path[0], p,  this_iter-c, input, f_num);
        if (tmp.size()> bill_num){
            continue;
        }
        double tmp_pay =  compute_target_pay(tmp);
//            cout<<this_iter-c << "__"<<tmp_pay<< endl;
        if(tmp_pay>=fl_cap+EPS){
            continue;
        }

        if(all_res.size()>=20){
            continue;
        }
        double fu_number_i = compute_fu_number_sum(tmp);
//            && (last_fu_num-EPS <= fu_number_i && fu_number_i<= last_fu_num+EPS)
//            auto cl = tmp_pay-EPS<last_pay && last_pay<tmp_pay+EPS;
        if((tmp_pay-EPS<last_pay && last_pay<tmp_pay+EPS)&&(last_fu_num-EPS <= fu_number_i && fu_number_i<= last_fu_num+EPS)){
            continue;
        }
        res_bill_list = tmp;
        res_pay = tmp_pay;
        last_pay = res_pay;
        last_fu_num = fu_number_i;
        db_return res_i;
        res_i.amount_sum = res_pay;
        res_i.fu_number_sum = fu_number_i;
        vector<bill_element> new_res_bill_list;
        for(auto single_bill_addr : res_bill_list){
            new_res_bill_list.push_back(*single_bill_addr);
        }
        res_i.detail = new_res_bill_list;
        all_res.push_back(res_i);
    }


    if(all_res.size()<20){
        int num_step_end = 100;
        int num_span_end = f_num/num_step_end;
        for(int lk=1; lk<num_step_end; lk++){
            c = c+ lk*num_span_end;
            if(this_iter-c<=1)break;
            vector<bill_element*> tmp =  road_search(&path[0], p,  this_iter-c, input, f_num);
            if (tmp.size()> bill_num){
                continue;
            }
            double tmp_pay =  compute_target_pay(tmp);
//            cout<<this_iter-c << "__"<<tmp_pay<< endl;
            if(tmp_pay<fl_cap+EPS&&(fl_cap - tmp_pay)<=double(residule)+EPS){
                double fu_number_i = compute_fu_number_sum(tmp);
//            && (last_fu_num-EPS <= fu_number_i && fu_number_i<= last_fu_num+EPS)
//            auto cl = tmp_pay-EPS<last_pay && last_pay<tmp_pay+EPS;
                if((tmp_pay-EPS<last_pay && last_pay<tmp_pay+EPS)&&(last_fu_num-EPS <= fu_number_i && fu_number_i<= last_fu_num+EPS)){
                    continue;
                }
                res_bill_list = tmp;
                res_pay = tmp_pay;
                last_pay = res_pay;
                last_fu_num = fu_number_i;
                db_return res_i;
                res_i.amount_sum = res_pay;
                vector<bill_element> new_res_bill_list;
                for(auto single_bill_addr : res_bill_list){
                    new_res_bill_list.push_back(*single_bill_addr);
                }
                res_i.detail = new_res_bill_list;
                all_res.push_back(res_i);
            }
        }

    }
    delete[] path;
    delete[] tmp_f;
    delete[] f;
    return all_res;

}



vector<db_return> db_process_longji(vector<bill_element>& input, int cap, int residule, bool best, double fl_cap, int bill_num, int offset=0){

    vector<db_return> all_res;
    int n = input.size();
    int max_iter = n+15;
    float ratio = fl_cap/double(cap);
    int f_num = cap+1+max_iter;   // todo 这里这么写应该是针对每个bill的amount 取 floor
//    bool path[n][cap+1+max_iter];
    residule = int(fl_cap)/8;
    bool *path = new bool[n*f_num];
    memset(path, 0, n*f_num);
//    vector<vector<bool>> path(n, vector<bool>(cap+1+max_iter));
    int* f =  new int[cap+1+max_iter];
//    vector<int> f(cap+1+max_iter);
    memset(f, 0, (cap+1+max_iter)*sizeof(int));
    for (size_t j=0; j<cap+1+max_iter; j++){
        if(j>=input[0].amount){
            path[j]=true;
            f[j] = input[0].amount;
        }
    }

    int i;   //记录终止的状态
    int* tmp_f = new int[f_num];
    for(i=1; i<n; i++){
//        tmp_f = f;
        memcpy(tmp_f, f, f_num*4);
        int amount_i = input[i].amount;
        omp_set_num_threads(4);
#pragma omp parallel for
        for (size_t j = cap+max_iter; j>=amount_i-1; j--){
//            tmp_r[j] = f[j-amount_i] + amount_i;
            if(f[j]<= tmp_f[j-amount_i] + amount_i){
                f[j] = tmp_f[j-amount_i] + amount_i;
                path[i*f_num+j]=true;
            }
        }
    }
    int p = n-1;
//    int p = min(i, n-1);

    vector<bill_element*> res_bill_list;
    double res_pay = 0;
    int this_iter = cap + max_iter;
    double last_pay = 0.0;
    double last_fu_num = 0.0;
    int c=0;
    int num_bill_cal = 100000;
    for(c=0; c<max_iter+2; c++){
        vector<bill_element*> tmp =  road_search(&path[0], p,  this_iter-c, input, f_num);
        if (tmp.size()> bill_num){
            continue;
        }
        double tmp_pay =  compute_target_pay(tmp);
//            cout<<this_iter-c << "__"<<tmp_pay<< endl;
        if(tmp_pay<fl_cap+EPS&&(fl_cap - tmp_pay)<=double(residule)+EPS){
            res_bill_list = tmp;
            res_pay = tmp_pay;
            last_pay = res_pay;
            db_return res_i;
            res_i.amount_sum = res_pay;
            vector<bill_element> new_res_bill_list;
            for(auto single_bill_addr : res_bill_list){
                new_res_bill_list.push_back(*single_bill_addr);
            }
            res_i.detail = new_res_bill_list;
            all_res.push_back(res_i);
        }
    }
    int num_step = 200;
    int num_span = residule/num_step;
    double max_single_bill_cal = 0;
    int min_bill_size = 100000;
    for(int lk=1; lk<num_step; lk++){
        c = c+ lk*num_span;
        if(this_iter-c<=1)break;
        vector<bill_element*> tmp =  road_search(&path[0], p,  this_iter-c, input, f_num);
        if (tmp.size()> bill_num){
            continue;
        }
        double tmp_pay =  compute_target_pay(tmp);
        double tmp_pay_max = compute_max_pay(tmp);
//            cout<<this_iter-c << "__"<<tmp_pay<< endl;
        if(tmp_pay>=fl_cap+EPS){
            continue;
        }
        if(tmp_pay_max>max_single_bill_cal){
            max_single_bill_cal = tmp_pay_max;
            res_pay = tmp_pay;
            last_pay = res_pay;
            db_return res_i;
            res_i.amount_sum = res_pay;
            vector<bill_element> new_res_bill_list;
            for(auto single_bill_addr : res_bill_list){
                new_res_bill_list.push_back(*single_bill_addr);
            }
            res_i.detail = new_res_bill_list;
            all_res.push_back(res_i);
            continue;
        }
        if(tmp.size() < min_bill_size){
            min_bill_size = tmp.size();
            res_pay = tmp_pay;
            last_pay = res_pay;
            db_return res_i;
            res_i.amount_sum = res_pay;
            vector<bill_element> new_res_bill_list;
            for(auto single_bill_addr : res_bill_list){
                new_res_bill_list.push_back(*single_bill_addr);
            }
            res_i.detail = new_res_bill_list;
            all_res.push_back(res_i);
        }
    }


    if(all_res.size()<30){
        int num_step_end = 100;
        int num_span_end = f_num/num_step_end;
        for(int lk=1; lk<num_step_end; lk++){
            c = c+ lk*num_span_end;
            if(this_iter-c<=1)break;
            vector<bill_element*> tmp =  road_search(&path[0], p,  this_iter-c, input, f_num);
            if (tmp.size()> bill_num){
                continue;
            }
            double tmp_pay =  compute_target_pay(tmp);
            double tmp_pay_max = compute_max_pay(tmp);
            if(tmp_pay_max>max_single_bill_cal){
                max_single_bill_cal = tmp_pay_max;
                res_pay = tmp_pay;
                last_pay = res_pay;
                db_return res_i;
                res_i.amount_sum = res_pay;
                vector<bill_element> new_res_bill_list;
                for(auto single_bill_addr : res_bill_list){
                    new_res_bill_list.push_back(*single_bill_addr);
                }
                res_i.detail = new_res_bill_list;
                all_res.push_back(res_i);
                continue;
            }
            if(tmp.size() < min_bill_size){
                min_bill_size = tmp.size();
                res_pay = tmp_pay;
                last_pay = res_pay;
                db_return res_i;
                res_i.amount_sum = res_pay;
                vector<bill_element> new_res_bill_list;
                for(auto single_bill_addr : res_bill_list){
                    new_res_bill_list.push_back(*single_bill_addr);
                }
                res_i.detail = new_res_bill_list;
                all_res.push_back(res_i);
            }

        }

    }
    delete[] path;
    delete[] tmp_f;
    delete[] f;
    return all_res;

}





db_return db_process_v3(vector<bill_element>& input, int cap, int residule, bool best, double fl_cap, int bill_num, int offset=0){
    db_return res;
    int n = input.size();
    int max_iter = n+15;
    float ratio = fl_cap/double(cap);
    int f_num = cap+1+max_iter;   // todo 这里这么写应该是针对每个bill的amount 取 floor
//    bool path[n][cap+1+max_iter];
    bool *path = new bool[n*f_num];
    memset(path, 0, n*f_num);
//    vector<vector<bool>> path(n, vector<bool>(cap+1+max_iter));
    int* f =  new int[cap+1+max_iter];
//    vector<int> f(cap+1+max_iter);
    memset(f, 0, (cap+1+max_iter)*sizeof(int));
    for (size_t j=0; j<cap+1+max_iter; j++){
        if(j>=input[0].amount){
            path[j]=true;
            f[j] = input[0].amount;
        }
    }


    int i;   //记录终止的状态
    int* tmp_f = new int[f_num];
    for(i=1; i<n; i++){
//        tmp_f = f;
        memcpy(tmp_f, f, f_num*4);
        int amount_i = input[i].amount;
        omp_set_num_threads(4);
#pragma omp parallel for
        for (size_t j = cap+max_iter; j>=amount_i-1; j--){
//            tmp_r[j] = f[j-amount_i] + amount_i;
            if(f[j]<= tmp_f[j-amount_i] + amount_i){
                f[j] = tmp_f[j-amount_i] + amount_i;
                path[i*f_num+j]=true;
            }
        }
    }
    int p = n-1;
//    int p = min(i, n-1);
    if(best){
        vector<bill_element*> res_bill_list;
        double res_pay = 0;
        int this_iter = cap + max_iter;
        for(int c=0; c<max_iter+2; c++){
//            if(c%50==0){
//                cout<<"asd"<<endl;
//            }
            vector<bill_element*> tmp =  road_search(&path[0], p,  this_iter-c, input, f_num);

            double tmp_pay =  compute_target_pay(tmp);
            if (tmp.size()> bill_num){
                continue;
            }
//            cout<<this_iter-c << "__"<<tmp_pay<< endl;
            if(tmp_pay<fl_cap+EPS&&res_pay<tmp_pay){
                res_bill_list = tmp;
                res_pay = tmp_pay;
            }
        }
        res.amount_sum = res_pay;
        vector<bill_element> new_res_bill_list;
        for(auto single_bill_addr : res_bill_list){
            new_res_bill_list.push_back(*single_bill_addr);
        }
        res.detail = new_res_bill_list;
    }
    else{

        vector<bill_element*> res_bill_list;
        double res_pay = 0;
        int ts_len = n+1;
        double fu_score = 0;
        int residule_cut = int(residule/ratio)+1;
        int npts = 200;
        int span_iter = max(residule_cut/npts, 1);
        int span_sum = (int(residule_cut)+max_iter)/span_iter+3;  //这里要设置条件残差不能比 支付金额大
        int this_iter = cap+max_iter;
        for(int k=0; k<span_sum; k++){
            if(this_iter-span_iter*k<=0){
                break;
            }
            int cs = this_iter-span_iter*k;
            vector<bill_element*> tmp = road_search(&path[0], p, cs, input, f_num);
            if (tmp.size()> bill_num){
                continue;
            }
            if(tmp.size()<ts_len){
                double tmp_pay = compute_target_pay(tmp);
//                double tmp_pay =  compute_target_pay(tmp);
//                cout<<f[this_iter-span_iter*k]<<"______"<<k<< "____" << tmp_pay <<endl;
                if(tmp_pay<=fl_cap+EPS&&(fl_cap-tmp_pay)< double(residule)+EPS){
                    res_bill_list = tmp;
                    ts_len = tmp.size();
                    res_pay = tmp_pay;
                }
            }
        }
        res.amount_sum = res_pay;
        vector<bill_element> new_res_bill_list;
        for(auto single_bill_addr : res_bill_list){
            new_res_bill_list.push_back(*single_bill_addr);
        }
        res.detail = new_res_bill_list;
    }
    delete[] path;
    delete[] f;
    delete[] tmp_f;
//    double tt3 = omp_get_wtime();
//    cout<<tt2-tt1<<"******"<<tt3-tt2<<endl;
    return res;
}




namespace py = pybind11;
PYBIND11_MODULE(db, m){
    m.doc() = "simple example";
    py::class_<bill_element>(m, "bill_element")
            .def(py::init<string, int, double>())
            .def(py::init<string, int>())
            .def(py::init<string, int, double, double>())
            .def_readwrite("id", &bill_element::id_)
            .def_readwrite("amount", &bill_element::amount)
            .def_readwrite("raw_amount", &bill_element::raw_amount)
            .def_readwrite("fu_number", &bill_element::fu_number);




    py::class_<db_return>(m, "db_return")
            .def(py::init<>())
            .def_readwrite("amount_sum", &db_return::amount_sum)
            .def_readwrite("detail", &db_return::detail)
            .def_readwrite("fu_number_sum", &db_return::fu_number_sum);
//    py::class_<batch_db_return>(m, "batch_db_return")
//            .def(py::init<>())
//            .def_readwrite("db_return_list", &batch_db_return::db_return_list);


    m.def("db_process_v2", &db_process_v2);
    m.def("batch_db_process_v2", &batch_db_process_v2);
    m.def("db_process_discount", &db_process_discount);
    m.def("db_process_v3", &db_process_v3);
    m.def("db_process_v4", &db_process_v4);
    m.def("db_process_v5", &db_process_v5);
}
