#include <string>
#include <pybind11/stl.h>
#include <algorithm>
//#include <pybind11/pybind11.h>
#include<iostream>
double EPS=0.001;
using namespace std;
struct bill_element{
    int amount;
    double raw_amount = 0.0;
    string id_;

    bill_element(string n, int m){
        this->id_ = n;
        this->amount = m;
    }

    bill_element(string n, int m, double t){
        this->id_ = n;
        this->amount = m;
        this->raw_amount = t;
    }
};






struct db_return{
    double amount_sum;
    vector<bill_element> detail;
    db_return(double sum, vector<bill_element> detail){
        this->amount_sum = sum;
        this->detail = detail;
    }
    db_return(){}
};



//struct batch_db_return{
//    vector<db_return> db_return_list;
//    batch_db_return(){}
//};



vector<bill_element> road_search(vector<vector<bool>> & path, int end_ind, size_t cap, vector<bill_element>& input){
    vector<bill_element> res;
    while(end_ind>=0){
        if(path[end_ind][cap]){
            res.push_back(input[end_ind]);
            cap -= input[end_ind].amount;
        }
        end_ind--;
    }
    return res;
}





db_return db_process(vector<bill_element>& input, int cap, int residule, bool best){
    db_return res;
    int n = input.size();
    vector<vector<bool>> path(n, vector<bool>(cap+1));
    vector<int> f(cap+1);
    for (size_t j=0; j<cap+1;j++){
        if(j>=input[0].amount){
            path[0][j]=true;
            f[j] = input[0].amount;
        }
    }


    int i;   //记录终止的状态

    for(i=1; i<n; i++){
        int amount_i = input[i].amount;
        for (size_t j = cap; j>=amount_i; j--){              //j>=amount_i 就保证了 f[j]是不会超出cap界线的
            if(f[j]<= f[j-amount_i] + amount_i){
                f[j] = f[j-amount_i]+amount_i;
                path[i][j]=true;
            }
        }
        if(!best&&(cap - f[cap]<residule)){
            break;
        }
    }

//    int p = n-1;
    int p = min(i, n-1);
    vector<bill_element> detail = road_search(path, p, cap, input);
    res.amount_sum = f[cap];
    res.detail = detail;
    return res;

}




double compute_target_pay(vector<bill_element> & in){
    double sum = 0;
    for(auto p : in){
        sum += p.raw_amount;
    }
    return sum;
}


db_return db_process_v2(vector<bill_element>& input, int cap, int residule, bool best, double fl_cap){

    db_return res;
    int n = input.size();
    int max_iter = n;
    vector<vector<bool>> path(n, vector<bool>(cap+1+max_iter));
    vector<int> f(cap+1+max_iter);
    for (size_t j=0; j<cap+1+max_iter;j++){
        if(j>=input[0].amount){
            path[0][j]=true;
            f[j] = input[0].amount;
        }
    }


    int i;   //记录终止的状态

    for(i=1; i<n; i++){
        int amount_i = input[i].amount;
        for (size_t j = cap+max_iter; j>=amount_i; j--){              //j>=amount_i 就保证了 f[j]是不会超出cap界线的
            if(f[j]<= f[j-amount_i] + amount_i){
                f[j] = f[j-amount_i]+amount_i;
                path[i][j]=true;
            }
        }
    }

    int p = n-1;
//    int p = min(i, n-1);
    if(best){
        vector<bill_element> res_bill_list;
        double res_pay = 0;
        int this_iter = cap + max_iter;
        for(int c=0; c<max_iter+2; c++){
            vector<bill_element> tmp =  road_search(path, p,  this_iter-c, input);
            double tmp_pay =  compute_target_pay(tmp);
            if(tmp_pay<fl_cap+EPS&&res_pay<tmp_pay){
                res_bill_list = tmp;
                res_pay = tmp_pay;
            }
        }

        res.amount_sum = res_pay;
        res.detail = res_bill_list;
    }
    else{
        vector<bill_element> res_bill_list;
        double res_pay = 0;
        int ts_len = n+1;
        int span_iter = min(100, int(residule));
        int span_sum = (int(residule)+max_iter)/span_iter+1;
        int this_iter = cap+max_iter;
        for(int k=0; k<span_sum; k++){
            vector<bill_element> tmp = road_search(path, p, this_iter-span_iter*k, input);
            if(tmp.size()<ts_len){
                double tmp_pay = compute_target_pay(tmp);
                if(tmp_pay<fl_cap+EPS&&(fl_cap-tmp_pay)< double(residule)){
                    res_bill_list = tmp;
                    ts_len = tmp.size();
                    res_pay = tmp_pay;
                }
            }
        }
        res.amount_sum = res_pay;
        res.detail = res_bill_list;
    }

    return res;
}




map<string, db_return> batch_db_process_v2(vector<bill_element>& input, int residule, bool best,  map<string, double> &payment, map<string, double> &payment_raw){

    double payment_max_double = 0;
    for(auto p :payment){
        if(p.second>payment_max_double) payment_max_double = p.second;
    }
    int payment_max = int(payment_max_double)+1;
    int n = input.size();
    int max_iter = n;
    vector<bill_element> detail;
    vector<vector<bool>> path(n, vector<bool>(payment_max+1+max_iter));
    vector<int> f(payment_max+1+max_iter);
    for (int j=0; j<payment_max+1+max_iter;j++){
        if(j>=input[0].amount){
            path[0][j]=true;
            f[j] = input[0].amount;
        }
    }

    int i;   //记录终止的状态

    for(i=1; i<n; i++){
        int amount_i = input[i].amount;
        for (int j = payment_max+max_iter; j>=amount_i; j--){              //j>=amount_i 就保证了 f[j]是不会超出cap界线的
            if(f[j]<=f[j-amount_i] + amount_i){
                f[j] = f[j-amount_i]+amount_i;
                path[i][j]=true;
            }
        }
    }





    map<string, db_return> batch_res;    //当最匹配时候可以复用path结果
    if(best){
        int p = n-1;
        for(auto tk:payment){
            int cap = int(tk.second)+1;
            double res_pay = 0;
            int this_iter = cap + max_iter;
            vector<bill_element> res_bill_list;
            double des_pay = payment_raw[tk.first];
            for(int c=0; c<max_iter+2; c++){
                vector<bill_element> tmp =  road_search(path, p,  this_iter-c, input);
                double tmp_pay =  compute_target_pay(tmp);
                if(tmp_pay<des_pay+EPS&&res_pay<tmp_pay){
                    res_bill_list = tmp;
                    res_pay = tmp_pay;
                }
            }

            db_return db_tmp = db_return(res_pay, res_bill_list);
            batch_res[tk.first] = db_tmp;
        }
    }
    else{
        int p = n-1;
        for(auto tk:payment){
            vector<bill_element> res_bill_list;
            int cap = tk.second+1;
            double res_pay = 0;
            int ts_len = n+1;
            int span_iter = min(100, int(residule));
            int span_sum = (int(residule)+max_iter)/span_iter+1;

            double des_pay = payment_raw[tk.first];
//            int span_inter = residule/span_sum;
            int this_iter = cap+max_iter;
            for(int k=0; k<span_sum; k++){
                vector<bill_element> tmp = road_search(path, p, this_iter-span_iter*k, input);
                if(tmp.size()<ts_len){
                    double tmp_pay = compute_target_pay(tmp);
                    if(tmp_pay<des_pay+EPS&&(des_pay-tmp_pay)<double(residule)){
                        res_bill_list = tmp;
                        ts_len = tmp.size();
                        res_pay = tmp_pay;
                    }
                }
            }
            db_return db_tmp = db_return(res_pay, res_bill_list);
            batch_res[tk.first] = db_tmp;
        }
    }

    return batch_res;


}



map<string, db_return> batch_db_process(vector<bill_element>& input, int residule, bool best,  map<string, int> &payment){
    int payment_max = 0;
    for(auto p :payment){
        if(p.second>payment_max) payment_max = p.second;
    }
    int n = input.size();
    vector<bill_element> detail;
    vector<vector<bool>> path(n, vector<bool>(payment_max+1));
    vector<int> f(payment_max+1);
    for (int j=0; j<payment_max +1;j++){
        if(j>=input[0].amount){
            path[0][j]=true;
            f[j] = input[0].amount;
        }
    }

    int i;   //记录终止的状态

    for(i=1; i<n; i++){
        int amount_i = input[i].amount;
        for (int j = payment_max; j>=amount_i; j--){              //j>=amount_i 就保证了 f[j]是不会超出cap界线的
            if(f[j]<=f[j-amount_i] + amount_i){
                f[j] = f[j-amount_i]+amount_i;
                path[i][j]=true;
            }
        }
    }


    map<string, db_return> batch_res;    //当最匹配时候可以复用path结果
    if(best){
        int p = n-1;
        for(auto tk:payment){
            vector<bill_element> tmp =  road_search(path, p,  tk.second, input);
            db_return db_tmp = db_return(f[tk.second], tmp);
            batch_res[tk.first] = db_tmp;
        }
    }

    else{
        int p = n-1;
        for(auto tk:payment){
            vector<bill_element> ts;
            int ts_sum = 0;
            int ts_len = n+1;
            int span_sum = min(50, int(residule));
            int span_inter = int(residule)/span_sum;
            for(int k=0; k<span_sum; k++){
                vector<bill_element> tmp = road_search(path, p, tk.second-span_inter*k, input);
                if(tmp.size()<ts_len){
                    ts = tmp;
                    ts_len = tmp.size();
                    ts_sum =f[tk.second-span_inter*k];
                }
            }
            db_return db_tmp = db_return(ts_sum, ts);
            batch_res[tk.first] = db_tmp;
        }
    }

    return batch_res;


}





namespace py = pybind11;
PYBIND11_MODULE(db, m){
    m.doc() = "simple example";
    py::class_<bill_element>(m, "bill_element")
            .def(py::init<string, int, double>())
            .def_readwrite("id", &bill_element::id_)
            .def_readwrite("amount", &bill_element::amount)
            .def_readwrite("raw_amount", &bill_element::raw_amount);


    py::class_<db_return>(m, "db_return")
            .def(py::init<>())
            .def_readwrite("amount_sum", &db_return::amount_sum)
            .def_readwrite("detail", &db_return::detail);
//    py::class_<batch_db_return>(m, "batch_db_return")
//            .def(py::init<>())
//            .def_readwrite("db_return_list", &batch_db_return::db_return_list);

    m.def("db_process_v2", &db_process_v2);
    m.def("batch_db_process_v2", &batch_db_process_v2);
}
