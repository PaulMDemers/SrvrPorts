'use strict';

exports.total = items => items.reduce((sum, { count, cents }) => sum + count * cents, 0);
