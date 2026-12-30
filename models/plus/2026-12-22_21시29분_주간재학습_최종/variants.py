from regression import FourierRidge, WeeklyAutoReg, SARIMAX
import numpy as np

def design(self,index):
    daily=np.eye(24)[index.hour]
    dow=np.eye(7)[index.dayofweek]
    return np.column_stack([(index-self.start).days/365,daily,dow,(dow[:,:,None]*daily[:,None,:]).reshape(len(index),-1)])

class HourRidge(FourierRidge):
    design=design

class HourAutoReg(WeeklyAutoReg):
    design=design

class HourSARIMAX(SARIMAX):
    def fit(self,X,y):
        self.hours=np.unique(X.index.hour)[1:]
        return super().fit(X,y)

    def _exog(self,index):
        phase=2*np.pi*(index.dayofweek*24+index.hour).to_numpy()/168
        return np.column_stack([np.sin(phase),np.cos(phase),index.hour.to_numpy()[:,None]==self.hours])
