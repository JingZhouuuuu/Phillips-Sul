* 第二步。在脚本所在目录执行 do 02_extend.do，或附加 tables、history、all。
* 默认跑新增设定和公共基准。tables 只跑基准、逐维切换及窗口内重建。
version 16.0
args mode
if "`mode'"=="" {
    local mode "extend"
}
if !inlist("`mode'","extend","tables","history","all") {
    display as error "Options: tables, extend, history, all"
    exit 198
}
confirm file "extended_inputs/ready.txt"
confirm file "extended_inputs/design.dta"
if c(changed) {
    display as error "Save your data before running this do-file."
    exit 4
}
local input "extended_inputs/panels.dta"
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

use "extended_inputs/design.dta", clear
isid run_id
assert inlist(_N,743,859)
if "`mode'"=="tables" {
    keep if inlist(family,"base","dim_switch","window_rebuilt")
    assert _N==14
}
if "`mode'"=="history" {
    keep if run_id==1 | inrange(panel_id,22,36)
    if _N!=117 {
        display as error "Missing historical inputs. Add previous.xlsx and rerun 01_panels.py."
        log close nine
        exit 459
    }
}
if "`mode'"=="extend" {
    keep if run_id==1 | panel_id!=1 | family=="source"
    assert inlist(_N,630,746)
}
sort run_id
assert run_id[1]==1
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
    local pid = panel_id[1]
    local family = family[1]
    local lo = start[1]
    local hi = stop_year[1]
    local st = step[1]
    local q = trim[1]
    local c = cr[1]
    quietly use "`input'", clear
    quietly keep if panel_id==`pid' & inrange(year,`lo',`hi')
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
if "`mode'"=="all" {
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
if "`mode'"=="all" {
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
preserve
keep if inlist(family,"dim_switch","window_rebuilt","base")
export excel using "`outdir'/tables.xlsx", firstrow(variables) replace
restore
tempname markerfile
file open `markerfile' using "`outdir'/_SUCCESS.txt", write text replace
file write `markerfile' "Completed `nspec' empirical specifications using native Stata." _n
file close `markerfile'
log close nine
tempname pointer
file open `pointer' using "latest_extended.txt", write text replace
file write `pointer' "`outdir'" _n
file close `pointer'
