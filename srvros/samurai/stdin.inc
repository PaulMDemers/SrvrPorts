		if (pipe(input) < 0) {
			warn("input pipe:");
			goto err3;
		}
		close(input[1]);
		errno = posix_spawn_file_actions_adddup2(&actions, input[0], 0);
		if (!errno && input[0] != 0)
			errno = posix_spawn_file_actions_addclose(&actions, input[0]);
		if (errno) {
			warn("redirect stdin:");
			goto err3;
		}
