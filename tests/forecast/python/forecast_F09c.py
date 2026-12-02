"""F09c: Klein Model I, independent structural forecasts and uncertainty."""
import sys
import numpy as np
import gretl

NAMES = ('C','I','Wp','P','W','X','K')
EQNS = ['C 0 P P(-1) W', 'I 0 P P(-1) K1', 'Wp 0 X X(-1) A']
IDNS = ['P = X - T - Wp', 'W = Wp + Wg', 'X = C + I + G', 'K = K1 + I']
OPTS = dict(quiet=True, plot='none')


def array(x):
    if isinstance(x, gretl.Matrix):
        return np.asarray(x.to_numpy()).reshape(x.rows,x.cols).copy()
    return np.asarray(x).copy()


def setup(b):
    """Construct the structural matrices directly from the equations."""
    b = b.ravel()
    assert b.size == 12, b.shape
    G = np.eye(7)
    A = np.zeros((7,7))
    B = np.zeros((7,5))  # const, Wg, G, T, A (time trend)
    G[0,3], G[0,4] = -b[1], -b[3]
    A[0,3], B[0,0] = b[2], b[0]
    G[1,3] = -b[5]
    A[1,3], A[1,6], B[1,0] = b[6], b[7], b[4]
    G[2,5] = -b[9]
    A[2,5], B[2,0], B[2,4] = b[10], b[8], b[11]
    # Accounting identities, in the same order as IDNS.
    G[3,5], G[3,2], B[3,3] = -1, 1, -1
    G[4,2], B[4,1] = -1, 1
    G[5,0], G[5,1], B[5,2] = -1, -1, 1
    G[6,1], A[6,6] = -1, 1
    return G,A,B


def main():
    d = gretl.get_data('klein.gdt')
    d.new_series('W = Wp + Wg')
    d.new_series('A = t + (1918 - 1931)')
    d.new_series('K1 = K(-1)')
    Y = np.column_stack([array(d.get_series(v)).ravel() for v in NAMES])
    X = np.column_stack([np.ones(len(Y))]+[array(d.get_series(v)).ravel()
                                          for v in ('Wg','G','T','A')])
    assert Y.shape == (23,7) and X.shape == (23,5)
    assert np.all(np.isfinite(Y[1:])) and np.all(np.isfinite(X[1:]))
    d.sample('1921','1937')
    m = gretl.system(method='3sls', equations=EQNS, identities=IDNS,
                     endogs=' '.join(NAMES), data=d).fit()
    d.sample(full=True)
    assert (m.t1,m.t2) == (3,19), (m.t1,m.t2)
    G,A,B = setup(array(m.coeff))
    S = np.zeros((7,7))
    S[:3,:3] = array(m.sigma)
    Ginv = np.linalg.inv(G)
    R = np.linalg.solve(G,A)
    Q = Ginv @ S @ Ginv.T
    se1 = np.sqrt(np.diag(Q))
    cv = gretl.critical('t', .025, 17-4)
    print('T=17; df=13; condition(Gamma)=',np.linalg.cond(G))
    print('Reduced-form one-step SE:',se1)
    print('max |A-Gamma^-1 A|:',np.max(np.abs(A-R)))
    # Forecast origin: 1937; no holdout endogenous values in dynamic forecast.
    static = np.vstack([np.linalg.solve(G,A@Y[t-1]+B@X[t]) for t in range(16,23)])
    dyn = np.empty((4,7)); se = np.empty_like(dyn); oldse = np.empty_like(dyn)
    prev = Y[18].copy(); V = np.zeros((7,7)); Vbad = V.copy()
    for h,t in enumerate(range(19,23)):
        prev = np.linalg.solve(G,A@prev+B@X[t])
        dyn[h] = prev
        V = R@V@R.T+Q
        Vbad = A@Vbad@A.T+Q  # diagnostic for structural (not reduced) recursion
        se[h] = np.sqrt(np.diag(V)); oldse[h] = np.sqrt(np.diag(Vbad))
    failed=[]; saved=[]

    def check(label,a,b):
        a,b = np.asarray(a),np.asarray(b)
        ok = a.shape == b.shape and np.allclose(a,b,rtol=1e-8,atol=1e-9)
        error = np.max(np.abs(a-b)) if a.shape == b.shape else np.nan
        print(f'  {label}: {"OK" if ok else "FAIL"}; max error={error:.6g}; shape={a.shape}')
        if not ok: failed.append(label)

    # Check structural construction independently of the forecast mechanism.
    check('Gamma',array(m.Gamma),G)
    check('A',array(m.A),A)

    def run(label,result,ref,refse,first,cols=None):
        b,fig = result
        assert isinstance(b,gretl.Bundle) and fig is None
        f,e,lo,hi = [array(b[k]) for k in ('fcast','fcse','lower','upper')]
        check(label+' range', [b['t1'],b['t2']], [first,first+len(ref)-1])
        check(label+' point',f,ref)
        check(label+' SE',e,refse)
        check(label+' lower',lo,ref-cv*refse)
        check(label+' upper',hi,ref+cv*refse)
        check(label+' coverage',[b['alpha'],b['coverage']],[.05,.95])
        if cols is None:
            # Check all accounting identities independently of the solver.
            x = X[first-1:first-1+len(f)]
            check(label+' P identity',f[:,3],f[:,5]-x[:,3]-f[:,2])
            check(label+' W identity',f[:,4],f[:,2]+x[:,1])
            check(label+' X identity',f[:,5],f[:,0]+f[:,1]+x[:,2])
            if label in ('dynamic','auto','out of sample'):
                check(label+' K identity',f[:,6],np.r_[Y[18,6],f[:-1,6]]+f[:,1])
        saved.append((b,{k:array(b[k]) for k in ('fcast','fcse','lower','upper')}))
        return e

    actual = run('dynamic',m.fcast('1938','1941',dynamic=True,**OPTS),dyn,se,20)
    print('  diagnostic: max SE discrepancy vs structural A recursion:',np.max(np.abs(actual-oldse)))
    run('auto',m.fcast('1938','1941',**OPTS),dyn,se,20)
    run('out of sample',m.fcast(out_of_sample=True,**OPTS),dyn,se,20)
    run('static',m.fcast('1938','1941',static=True,**OPTS),static[3:],np.tile(se1,(4,1)),20)
    run('mixed auto',m.fcast('1935','1941',**OPTS),np.vstack((static[:3],dyn)),
        np.vstack((np.tile(se1,(3,1)),se)),17)
    run('mixed static',m.fcast('1935','1941',static=True,**OPTS),static,np.tile(se1,(7,1)),17)
    for j,name in enumerate(NAMES):
        run('selected '+name,m.fcast('1938','1941',name,**OPTS),dyn[:,j:j+1],se[:,j:j+1],20,j)
    for b,snapshot in saved:
        for k,v in snapshot.items():
            np.testing.assert_array_equal(array(b[k]),v)
    print('  result lifetime: OK')
    if failed:
        raise AssertionError('F09c failed: '+', '.join(failed))
    print('F09c: ALL OK')


if __name__ == '__main__':
    print('Python:',sys.version.split()[0], 'NumPy:',np.__version__,'Module:',gretl.__file__)
    main()
