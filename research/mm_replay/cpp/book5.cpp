// Como book.cpp, pero por cada segundo [t0, t1) escribe bid, ask, suma de tamaños de los 5 mejores niveles de compra
// y de venta (double; NaN si aún no hay libro), y al final tick_inf. Para el desequilibrio de 5 niveles (mm-golpes).
// Misma lógica que hist_day.read_book (muestra en s + 0,5 s antes de aplicar el mensaje siguiente).
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <map>
#include <string>
#include <vector>
#include <iostream>
#include <algorithm>
using namespace std;

static const char* parse_side(const char* p, map<double,double>& book) {
    // p apunta justo después de '[' de la lista
    while (*p) {
        while (*p == ' ' || *p == ',') p++;
        if (*p == ']') return p + 1;
        if (*p != '[') { p++; continue; }
        p++;  // dentro de ["p","s","n"]
        while (*p && *p != '"') p++;
        p++;
        double px = strtod(p, nullptr);
        while (*p && *p != '"') p++;
        p++;
        while (*p && *p != '"') p++;
        p++;
        double sz = strtod(p, nullptr);
        while (*p && *p != ']') p++;
        p++;
        if (sz > 0) book[px] = sz; else book.erase(px);
    }
    return p;
}

int main(int argc, char** argv) {
    long long t0 = atoll(argv[1]), t1 = atoll(argv[2]);
    long long T = t1 - t0;
    vector<double> out(4 * T, NAN);  // bid, ask, b5, a5
    map<double,double> bids, asks;
    long long nxt = t0;
    bool have = false;
    double last[4];
    vector<double> diffs;
    string line;
    ios::sync_with_stdio(false);
    while (getline(cin, line)) {
        const char* s = line.c_str();
        const char* q = strstr(s, "\"ts\":\"");
        if (!q) continue;
        long long ms = atoll(q + 6);
        while (nxt * 1000 + 500 < ms && nxt < t1) {
            if (have && nxt >= t0) { long long k = nxt - t0; for (int j = 0; j < 4; j++) out[4*k + j] = last[j]; }
            nxt++;
        }
        bool snap = strstr(s, "\"action\":\"snapshot\"") != nullptr;
        if (snap) { bids.clear(); asks.clear(); }
        const char* b = strstr(s, "\"bids\":[");
        const char* a = strstr(s, "\"asks\":[");
        if (b) parse_side(b + 8, bids);
        if (a) parse_side(a + 8, asks);
        if (snap && diffs.size() < 20 && bids.size() > 5) {
            vector<double> lv;
            for (auto it = bids.rbegin(); it != bids.rend() && lv.size() < 30; ++it) lv.push_back(it->first);
            sort(lv.begin(), lv.end());
            double m = INFINITY;
            for (size_t i = 1; i < lv.size(); i++) m = min(m, lv[i] - lv[i-1]);
            diffs.push_back(m);
        }
        if (bids.empty() || asks.empty()) continue;
        double bb = bids.rbegin()->first, ba = asks.begin()->first;
        if (ba <= bb) continue;
        double b5 = 0, a5 = 0; int n = 0;
        for (auto it = bids.rbegin(); it != bids.rend() && n < 5; ++it, ++n) b5 += it->second;
        n = 0;
        for (auto it = asks.begin(); it != asks.end() && n < 5; ++it, ++n) a5 += it->second;
        last[0] = bb; last[1] = ba; last[2] = b5; last[3] = a5;
        have = true;
    }
    while (nxt < t1 && have) { long long k = nxt - t0; for (int j = 0; j < 4; j++) out[4*k + j] = last[j]; nxt++; }
    double ti = diffs.empty() ? NAN : *min_element(diffs.begin(), diffs.end());
    fwrite(out.data(), sizeof(double), out.size(), stdout);
    fwrite(&ti, sizeof(double), 1, stdout);
    return 0;
}
