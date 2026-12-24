{
  # The report consumes the decoded feed from frames.app.
  'target_defaults': { 'include_dirs': ['include'] },
  'targets': [{
    'target_name': 'stats',
    'sources': ['addon.c', 'records.c'],
    'conditions': [
      ['OS=="srvros"', { 'defines': ['FEED_RECORDS=1'] }],
    ],
  }],
}
