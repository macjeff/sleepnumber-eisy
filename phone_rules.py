"""Which node values send a phone or Alexa alert."""
TITLE = 'Sleep Number'
QUIET = ('score',)
ONCE = ('score',)            # one score alert a day for each side, not one for every change
HOURS = {'score': (8, 12)}   # the night's score, after you are up
ROUTING_LOG = True           # the log says once which group each side goes to
# (nodedef, driver, label, bad values or 'count' or 'new', words, good values)
RULES = [
    ('snside', 'SCORE', 'score', set(range(1, 101)), {}, (0,)),
    ('controller', 'GV0', 'commands', {1}, {1: 'are not taking effect', 0: 'working'}, (0,)),
    ('controller', 'ST', 'connection', {0}, {0: 'to SleepIQ lost', 1: 'restored'}, (1,)),
    ('snbed', 'ST', 'bed', {0}, {0: 'is offline', 1: 'online'}, (1,)),
]
