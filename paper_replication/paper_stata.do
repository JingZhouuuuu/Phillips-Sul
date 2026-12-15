* 长三角 41 市数字经济论文。Stata 16+，UTF-8。请在新会话中运行并保存已有数据。
* 指定工作目录后，do paper_stata.do baseline 只跑基准。do paper_stata.do 运行114项。
* 输入 base_index.dta。只读取该文件，结果在 results 下按模式和时间分开。
* 需要 Du 的完整 psecta 程序和 Mata 库。可在 Stata 中运行 search psecta, all 查找安装包。
* 设计来自复现仓库的 design.csv。只包含单个基准面板可以支持的分析。
version 16.0
args mode
if "`mode'"=="" {
    local mode "main"
}
if !inlist("`mode'","baseline","main") {
    display as error "Run: do paper_stata.do baseline  OR  do paper_stata.do"
    exit 198
}
if c(changed) {
    display as error "Save your data before running this do-file."
    exit 4
}
local input "base_index.dta"
confirm file "`input'"
clear
set more off
capture mkdir "results"
local stamp = subinstr("`c(current_time)'",":","",.)
local day = subinstr("`c(current_date)'"," ","_",.)
local outdir "results/`mode'_`day'_`stamp'"
mkdir "`outdir'"
display as text "Output: `c(pwd)'/`outdir'"
capture log close nine
log using "`outdir'/run.log", name(nine) text replace
display "Stata version " c(stata_version)
foreach cmd in logtreg psecta imergeclub scheckmerge {
    capture which `cmd'
    if _rc {
        display as error "Missing `cmd'. Install Du's full Stata Journal package and Mata library: search psecta, all"
        log close nine
        exit 199
    }
    which `cmd'
}
use "`input'", clear
isid city_id year
assert _N==533
assert inrange(city_id,1,41) & city_id==int(city_id)
bysort city_id (year): assert _N==13 & year==2010+_n
assert !missing(ew,en) & ew>0 & en>0 & city_name!=""
foreach v in ew en {
    local storage : type `v'
    if "`storage'"!="double" {
        display as error "Use the original double-precision base_index.dta."
        exit 459
    }
}
clear

* A non-rejection at the full-panel stage yields one club. Unclassified cities
* remain missing inside the Du commands; use -1 only for exported comparisons.
capture program drop nine_fit
program define nine_fit, rclass
    syntax varname, KQ(real) CR(real) INITIAL(name) FINAL(name)
    quietly logtreg `varlist', kq(`kq')
    tempname coef stat
    scalar `coef' = e(beta)
    scalar `stat' = e(tstat)
    local obs = e(nreg)
    if missing(`coef',`stat') {
        display as error "Undefined overall log-t test"
        exit 498
    }
    if `stat' < -1.65 {
        quietly psecta `varlist', kq(`kq') cr(`cr') incr(.05) maxcr(50) ///
            fr(0) gen(`initial') noprtlogtreg
        confirm variable `initial'
        local ng = e(nclub)
        if `ng'>1 {
            quietly imergeclub `varlist', club(`initial') kq(`kq') imore gen(`final') noprtlogtreg
        }
        else {
            generate int `final' = `initial'
        }
    }
    else {
        generate int `initial' = 1
        generate int `final' = 1
    }
    quietly replace `initial' = -1 if missing(`initial')
    quietly replace `final' = -1 if missing(`final')
    return scalar beta = `coef'
    return scalar tstat = `stat'
    return scalar nreg = `obs'
end

* 1 个基准，101 个路径点，6 个准入阈值，1 个截尾比例对照，5 个固定指数时间窗口。
* 保留原运行编号。路径右侧 en 表示当前混合指数。截尾比率记录为 trim。
input int run_id str16 family str20 spec int step double trim double cr int start int stop_year int mask
1 "base" "base" 100 0.3 0.0 2011 2023 -1
2 "path" "path_000" 0 0.3 0.0 2011 2023 -1
3 "path" "path_001" 1 0.3 0.0 2011 2023 -1
4 "path" "path_002" 2 0.3 0.0 2011 2023 -1
5 "path" "path_003" 3 0.3 0.0 2011 2023 -1
6 "path" "path_004" 4 0.3 0.0 2011 2023 -1
7 "path" "path_005" 5 0.3 0.0 2011 2023 -1
8 "path" "path_006" 6 0.3 0.0 2011 2023 -1
9 "path" "path_007" 7 0.3 0.0 2011 2023 -1
10 "path" "path_008" 8 0.3 0.0 2011 2023 -1
11 "path" "path_009" 9 0.3 0.0 2011 2023 -1
12 "path" "path_010" 10 0.3 0.0 2011 2023 -1
13 "path" "path_011" 11 0.3 0.0 2011 2023 -1
14 "path" "path_012" 12 0.3 0.0 2011 2023 -1
15 "path" "path_013" 13 0.3 0.0 2011 2023 -1
16 "path" "path_014" 14 0.3 0.0 2011 2023 -1
17 "path" "path_015" 15 0.3 0.0 2011 2023 -1
18 "path" "path_016" 16 0.3 0.0 2011 2023 -1
19 "path" "path_017" 17 0.3 0.0 2011 2023 -1
20 "path" "path_018" 18 0.3 0.0 2011 2023 -1
21 "path" "path_019" 19 0.3 0.0 2011 2023 -1
22 "path" "path_020" 20 0.3 0.0 2011 2023 -1
23 "path" "path_021" 21 0.3 0.0 2011 2023 -1
24 "path" "path_022" 22 0.3 0.0 2011 2023 -1
25 "path" "path_023" 23 0.3 0.0 2011 2023 -1
26 "path" "path_024" 24 0.3 0.0 2011 2023 -1
27 "path" "path_025" 25 0.3 0.0 2011 2023 -1
28 "path" "path_026" 26 0.3 0.0 2011 2023 -1
29 "path" "path_027" 27 0.3 0.0 2011 2023 -1
30 "path" "path_028" 28 0.3 0.0 2011 2023 -1
31 "path" "path_029" 29 0.3 0.0 2011 2023 -1
32 "path" "path_030" 30 0.3 0.0 2011 2023 -1
33 "path" "path_031" 31 0.3 0.0 2011 2023 -1
34 "path" "path_032" 32 0.3 0.0 2011 2023 -1
35 "path" "path_033" 33 0.3 0.0 2011 2023 -1
36 "path" "path_034" 34 0.3 0.0 2011 2023 -1
37 "path" "path_035" 35 0.3 0.0 2011 2023 -1
38 "path" "path_036" 36 0.3 0.0 2011 2023 -1
39 "path" "path_037" 37 0.3 0.0 2011 2023 -1
40 "path" "path_038" 38 0.3 0.0 2011 2023 -1
41 "path" "path_039" 39 0.3 0.0 2011 2023 -1
42 "path" "path_040" 40 0.3 0.0 2011 2023 -1
43 "path" "path_041" 41 0.3 0.0 2011 2023 -1
44 "path" "path_042" 42 0.3 0.0 2011 2023 -1
45 "path" "path_043" 43 0.3 0.0 2011 2023 -1
46 "path" "path_044" 44 0.3 0.0 2011 2023 -1
47 "path" "path_045" 45 0.3 0.0 2011 2023 -1
48 "path" "path_046" 46 0.3 0.0 2011 2023 -1
49 "path" "path_047" 47 0.3 0.0 2011 2023 -1
50 "path" "path_048" 48 0.3 0.0 2011 2023 -1
51 "path" "path_049" 49 0.3 0.0 2011 2023 -1
52 "path" "path_050" 50 0.3 0.0 2011 2023 -1
53 "path" "path_051" 51 0.3 0.0 2011 2023 -1
54 "path" "path_052" 52 0.3 0.0 2011 2023 -1
55 "path" "path_053" 53 0.3 0.0 2011 2023 -1
56 "path" "path_054" 54 0.3 0.0 2011 2023 -1
57 "path" "path_055" 55 0.3 0.0 2011 2023 -1
58 "path" "path_056" 56 0.3 0.0 2011 2023 -1
59 "path" "path_057" 57 0.3 0.0 2011 2023 -1
60 "path" "path_058" 58 0.3 0.0 2011 2023 -1
61 "path" "path_059" 59 0.3 0.0 2011 2023 -1
62 "path" "path_060" 60 0.3 0.0 2011 2023 -1
63 "path" "path_061" 61 0.3 0.0 2011 2023 -1
64 "path" "path_062" 62 0.3 0.0 2011 2023 -1
65 "path" "path_063" 63 0.3 0.0 2011 2023 -1
66 "path" "path_064" 64 0.3 0.0 2011 2023 -1
67 "path" "path_065" 65 0.3 0.0 2011 2023 -1
68 "path" "path_066" 66 0.3 0.0 2011 2023 -1
69 "path" "path_067" 67 0.3 0.0 2011 2023 -1
70 "path" "path_068" 68 0.3 0.0 2011 2023 -1
71 "path" "path_069" 69 0.3 0.0 2011 2023 -1
72 "path" "path_070" 70 0.3 0.0 2011 2023 -1
73 "path" "path_071" 71 0.3 0.0 2011 2023 -1
74 "path" "path_072" 72 0.3 0.0 2011 2023 -1
75 "path" "path_073" 73 0.3 0.0 2011 2023 -1
76 "path" "path_074" 74 0.3 0.0 2011 2023 -1
77 "path" "path_075" 75 0.3 0.0 2011 2023 -1
78 "path" "path_076" 76 0.3 0.0 2011 2023 -1
79 "path" "path_077" 77 0.3 0.0 2011 2023 -1
80 "path" "path_078" 78 0.3 0.0 2011 2023 -1
81 "path" "path_079" 79 0.3 0.0 2011 2023 -1
82 "path" "path_080" 80 0.3 0.0 2011 2023 -1
83 "path" "path_081" 81 0.3 0.0 2011 2023 -1
84 "path" "path_082" 82 0.3 0.0 2011 2023 -1
85 "path" "path_083" 83 0.3 0.0 2011 2023 -1
86 "path" "path_084" 84 0.3 0.0 2011 2023 -1
87 "path" "path_085" 85 0.3 0.0 2011 2023 -1
88 "path" "path_086" 86 0.3 0.0 2011 2023 -1
89 "path" "path_087" 87 0.3 0.0 2011 2023 -1
90 "path" "path_088" 88 0.3 0.0 2011 2023 -1
91 "path" "path_089" 89 0.3 0.0 2011 2023 -1
92 "path" "path_090" 90 0.3 0.0 2011 2023 -1
93 "path" "path_091" 91 0.3 0.0 2011 2023 -1
94 "path" "path_092" 92 0.3 0.0 2011 2023 -1
95 "path" "path_093" 93 0.3 0.0 2011 2023 -1
96 "path" "path_094" 94 0.3 0.0 2011 2023 -1
97 "path" "path_095" 95 0.3 0.0 2011 2023 -1
98 "path" "path_096" 96 0.3 0.0 2011 2023 -1
99 "path" "path_097" 97 0.3 0.0 2011 2023 -1
100 "path" "path_098" 98 0.3 0.0 2011 2023 -1
101 "path" "path_099" 99 0.3 0.0 2011 2023 -1
102 "path" "path_100" 100 0.3 0.0 2011 2023 -1
103 "cr" "cr_0.05" 100 0.3 0.05 2011 2023 -1
104 "cr" "cr_0.1" 100 0.3 0.1 2011 2023 -1
105 "cr" "cr_0.125" 100 0.3 0.125 2011 2023 -1
106 "cr" "cr_0.15" 100 0.3 0.15 2011 2023 -1
107 "cr" "cr_0.175" 100 0.3 0.175 2011 2023 -1
108 "cr" "cr_0.2" 100 0.3 0.2 2011 2023 -1
109 "trim" "trim_020" 100 0.2 0.0 2011 2023 -1
420 "window_fixed" "fixed_2012" 100 0.3 0.0 2012 2023 -1
422 "window_fixed" "fixed_2013" 100 0.3 0.0 2013 2023 -1
525 "window_fixed" "fixed_2014" 100 0.3 0.0 2014 2023 -1
527 "window_fixed" "fixed_2015" 100 0.3 0.0 2015 2023 -1
529 "window_fixed" "fixed_2016" 100 0.3 0.0 2016 2023 -1
end
isid run_id
sort run_id
assert spec[1]=="base" & _N==114
if "`mode'"=="baseline" {
    keep in 1
}
local nspec = _N
tempfile plan fits annual membership groups loo baseline crossright pairsfile transitions decisions
save `plan'
tempname F A M G L H D corrs
postfile `F' int run_id int periods int nreg double pearson double spearman ///
    double beta_ew double t_ew double beta_en double t_en ///
    int initial_ew int final_ew int uncl_ew int initial_en int final_en int uncl_en ///
    int npairs int same_ew int same_en int overlap int union_n int changed double jaccard ///
    int common_city int common_pairs int common_diff double common_j ///
    int base_diff_ew double base_j_ew int base_diff_en double base_j_en using `fits', replace
postfile `A' int run_id int year double rho using `annual', replace
postfile `M' int run_id int city_id str48 city_name int init_ew int init_en int final_ew int final_en using `membership', replace
postfile `G' str2 scheme int club int n_city double beta double tstat using `groups', replace
postfile `L' str2 scheme int club int omitted_id double tstat using `loo', replace
postfile `H' str2 scheme int club int year int n_city double mean_index double mean_h using `transitions', replace
postfile `D' int run_id int step str20 gate int n_city double beta double tstat double cutoff byte above using `decisions', replace
forvalues row = 1/`nspec' {
    quietly use in `row' using `plan', clear
    local r = run_id[1]
    local family = family[1]
    local lo = start[1]
    local hi = stop_year[1]
    local st = step[1]
    local q = trim[1]
    local c = cr[1]
    quietly use "`input'", clear
    quietly keep if inrange(year,`lo',`hi')
    keep city_id year city_name ew en
    isid city_id year
    local periods = `hi'-`lo'+1
    bysort city_id (year): assert _N==`periods' & year==`lo'+_n-1
    assert _N==41*`periods'
    assert ew>0 & en>0 & !missing(ew,en)
    if `st'==0 {
        quietly replace en=ew
    }
    if inrange(`st',1,99) {
        quietly replace en=(1-`st'/100)*ew+(`st'/100)*en
    }
    * No tie at the terminal ordering date in any specification in this release.
    foreach v in ew en {
        bysort year `v': assert _N==1 if year==`hi'
    }
    sort city_id year
    quietly xtset city_id year
    quietly correlate ew en
    matrix `corrs'=r(C)
    scalar nine_corr = `corrs'[1,2]
    assert !missing(nine_corr)
    bysort year: egen double re = rank(ew)
    bysort year: egen double rn = rank(en)
    scalar nine_rsum = 0
    forvalues y=`lo'/`hi' {
        quietly correlate re rn if year==`y'
        matrix `corrs'=r(C)
        scalar nine_rr = `corrs'[1,2]
        assert !missing(nine_rr)
        post `A' (`r') (`y') (nine_rr)
        scalar nine_rsum = nine_rsum+nine_rr
    }
    drop re rn
    foreach v in ew en {
        sort city_id year
        quietly nine_fit `v', kq(`q') cr(`c') initial(i_`v') final(f_`v')
        scalar nine_b_`v'=r(beta)
        scalar nine_t_`v'=r(tstat)
        local nr = r(nreg)
        assert `nr'==`periods'-round(`periods'*`q')
        foreach kind in i f {
            bysort city_id (year): assert `kind'_`v'==`kind'_`v'[1]
            egen byte marker = tag(`kind'_`v') if `kind'_`v'>0
            quietly count if marker==1
            local `kind'_`v'_n = r(N)
            drop marker
        }
        quietly count if year==`hi' & f_`v' < 0
        local un_`v' = r(N)
        if `r'==1 {
            quietly levelsof f_`v' if f_`v'>0, local(clubs)
            foreach g of local clubs {
                quietly levelsof city_id if f_`v'==`g', local(ids)
                local m : word count `ids'
                forvalues yr=`lo'/`hi' {
                    quietly summarize `v' if year==`yr', meanonly
                    scalar nine_yearmean=r(mean)
                    quietly summarize `v' if year==`yr' & f_`v'==`g', meanonly
                    post `H' ("`v'") (`g') (`yr') (`m') (r(mean)) (r(mean)/nine_yearmean)
                }
                quietly logtreg `v' if f_`v'==`g', kq(`q')
                post `G' ("`v'") (`g') (`m') (e(beta)) (e(tstat))
                if `m'>2 {
                    foreach id of local ids {
                        quietly logtreg `v' if f_`v'==`g' & city_id!=`id', kq(`q')
                        post `L' ("`v'") (`g') (`id') (e(tstat))
                    }
                }
            }
        }
    }
    * Post-hoc subset tests at the four transitions in the revised grid.
    * These diagnostics do not enter the classification. Python trace.json
    * identifies the candidate cores and the tested decisions independently.
    if "`family'"=="path" & inlist(`st',28,29,32,33,43,44,51,52) {
        if inlist(`st',28,29) {
            assert (i_en==1)==inlist(city_name,"杭州","南京","金华","苏州")
            quietly logtreg en if i_en!=1, kq(`q')
            local gate remainder_37
            local cutoff=-1.65
        }
        else if inlist(`st',32,33) {
            quietly logtreg en if inlist(city_name,"杭州","南京","苏州"), kq(`q')
            local gate candidate_suzhou
            local cutoff=0
        }
        else if inlist(`st',43,44) {
            bysort year: egen double terminal_rank = rank(-en)
            bysort city_id (year): generate byte in_three = terminal_rank[_N]<=3
            quietly logtreg en if in_three==1, kq(`q')
            local gate top_three
            local cutoff=-1.65
        }
        else {
            quietly logtreg en if inlist(city_name,"杭州","南京","金华","上海","苏州","无锡"), kq(`q')
            local gate candidate_wuxi
            local cutoff=0
        }
        post `D' (`r') (`st') ("`gate'") (e(N)) (e(beta)) (e(tstat)) (`cutoff') (e(tstat)>`cutoff')
    }
    quietly keep if year==`hi'
    keep city_id city_name i_ew i_en f_ew f_en
    sort city_id
    forvalues j=1/41 {
        post `M' (`r') (city_id[`j']) (city_name[`j']) (i_ew[`j']) (i_en[`j']) (f_ew[`j']) (f_en[`j'])
    }
    if `r'==1 {
        preserve
        keep city_id f_ew f_en
        rename (f_ew f_en) (b_ew b_en)
        save `baseline', replace
        restore
    }
    quietly merge 1:1 city_id using `baseline', assert(match) nogen
    quietly count if f_ew>0 & f_en>0
    local n_common=r(N)
    drop i_ew i_en
    rename (city_id city_name) (id1 name1)
    preserve
    rename (id1 name1 f_ew f_en b_ew b_en) (id2 name2 g_ew g_en a_ew a_en)
    quietly save `crossright', replace
    restore
    quietly cross using `crossright'
    quietly keep if id1<id2
    isid id1 id2
    assert _N==820
    foreach v in ew en {
        generate byte same_`v'=f_`v'>0 & f_`v'==g_`v'
        generate byte bs_`v'=b_`v'>0 & b_`v'==a_`v'
        quietly count if same_`v' != bs_`v'
        local bd_`v' = r(N)
        quietly count if same_`v' | bs_`v'
        local bu = r(N)
        quietly count if same_`v' & bs_`v'
        local bj_`v' = cond(`bu'>0, r(N)/`bu', .)
        quietly count if same_`v'
        local same_`v'=r(N)
    }
    if `r'==1 {
        preserve
        keep id1 id2 name1 name2 same_ew same_en
        sort id1 id2
        quietly save `pairsfile', replace
        restore
    }
    generate byte joint = min(f_ew,f_en,g_ew,g_en)>0
    quietly count if same_ew & same_en
    local inter=r(N)
    quietly count if same_ew | same_en
    local un=r(N)
    local diff=`un'-`inter'
    quietly count if joint
    local cp=r(N)
    assert `cp'==`n_common'*(`n_common'-1)/2
    quietly count if joint & (same_ew | same_en)
    local cu=r(N)
    quietly count if joint & same_ew & same_en
    local ci=r(N)
    post `F' (`r') (`periods') (`nr') (nine_corr) (nine_rsum/`periods') ///
        (nine_b_ew) (nine_t_ew) (nine_b_en) (nine_t_en) ///
        (`i_ew_n') (`f_ew_n') (`un_ew') (`i_en_n') (`f_en_n') (`un_en') ///
        (820) (`same_ew') (`same_en') (`inter') (`un') (`diff') (cond(`un'>0,`inter'/`un',.)) ///
        (`n_common') (`cp') (`cu'-`ci') (cond(`cu'>0,`ci'/`cu',.)) ///
        (`bd_ew') (`bj_ew') (`bd_en') (`bj_en')
    if mod(`row',25)==0 | `row'==`nspec' {
        display "Completed `row' / `nspec' comparisons"
    }
}
foreach handle in F A M G L H D {
    postclose ``handle''
}
local files summary annual membership club_tests leave_one baseline_pairs transition decision_checks
local stores fits annual membership groups loo pairsfile transitions decisions
forvalues k=1/8 {
    local out : word `k' of `files'
    local obj : word `k' of `stores'
    use ``obj'', clear
    foreach var of varlist _all {
        local storage : type `var'
        if "`storage'"=="double" {
            format `var' %23.16g
        }
    }
    quietly count
    if r(N)==0 {
        continue
    }
    quietly export delimited using "`outdir'/`out'.csv", replace datafmt
}
* Add the study design, including the denominator for each share.
use `fits', clear
merge 1:1 run_id using `plan', assert(match) nogen
sort run_id
generate double lambda = step/100 if substr(family,1,4)=="path"
generate double changed_share = changed/npairs
generate double common_changed_share = common_diff/common_pairs if common_pairs>0
assert overlap + changed == union_n
assert npairs == 820
order run_id family spec lambda start stop_year trim cr mask
list run_id t_ew t_en spearman changed jaccard if family=="base", noobs
if "`mode'"!="baseline" {
    quietly count if family=="path"
    assert r(N)==101
    quietly count if family=="path" & changed>0
    display "Grid points departing from EW: " r(N)
    summarize changed if family=="path"
}
save "`outdir'/metrics.dta", replace
export delimited using "`outdir'/metrics.csv", replace
* 对照原论文的统计量，差异只作提示，绝不覆盖实际估计值。
display as text "Compare with the archived Python results:"
display as text "EW t = -6.0553, EN t = -7.8612, annual mean rho = 0.9963, same-club pairs = 610"
quietly count if family=="base" & abs(t_ew+6.055320168544238)<0.000001 & abs(t_en+7.861207820912128)<0.000001 & changed==0 & overlap==610 & abs(spearman-0.996274457250067)<1e-10
if r(N)!=1 {
    display as error "Baseline differs from reference. Review data and installed ado versions."
}
if "`mode'"=="main" {
    quietly count if family=="path" & changed>0
    local different = r(N)
    quietly summarize changed if family=="path", meanonly
    local maximum = r(max)
    display as result "Path deviations: `different'/101. Maximum: `maximum'/820."
    if `different'!=23 | `maximum'!=78 {
        display as error "Path summary differs from the reference (23, 78). Review run.log."
    }
}
export excel using "`outdir'/metrics.xlsx", firstrow(variables) replace
display as result "Output folder: `c(pwd)'/`outdir'"
tempname markerfile
file open `markerfile' using "`outdir'/_SUCCESS.txt", write text replace
file write `markerfile' "Completed `nspec' empirical specifications using native Stata." _n
file close `markerfile'
log close nine
