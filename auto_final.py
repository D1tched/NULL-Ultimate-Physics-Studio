"""Session-scoped, explicit opt-in review countdown. No approval side effects."""
import time,math
class AutoBatch:
 def __init__(self,clock=time.monotonic,seconds=300):
  self.clock=clock;self.seconds=seconds;self.reset(False)
 def reset(self,enabled=False):
  self.enabled=enabled;self.items={};self.deadline=None;self.paused=None
 @property
 def waiting(self):return self.deadline is not None or self.paused is not None
 def add(self,k,rec):
  if self.enabled:self.items[k]=rec
 def discard(self,k):self.items.pop(k,None)
 def arm(self):
  if self.enabled and self.items and not self.waiting:self.deadline=self.clock()+self.seconds
 def remaining(self):
  if self.paused is not None:return max(0,math.ceil(self.paused))
  if self.deadline is not None:return max(0,math.ceil(self.deadline-self.clock()))
  return self.seconds
 def toggle(self):
  if self.paused is not None:self.deadline=self.clock()+self.paused;self.paused=None
  elif self.deadline is not None:self.paused=max(0,self.deadline-self.clock());self.deadline=None
 def unarm(self):self.deadline=None;self.paused=None
 def due(self):return self.deadline is not None and self.clock()>=self.deadline
 def take(self):
  if not self.due():return []
  items=list(self.items.values());self.reset(False);return items
