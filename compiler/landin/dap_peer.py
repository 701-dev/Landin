#!/usr/bin/env python3
"""Debugger peers for asynchronous records, reverse requests and failures."""
import json
import sys


def receive():
    header = sys.stdin.buffer.readline()
    size = int(header.split(b':')[1])
    assert sys.stdin.buffer.readline() == b'\r\n'
    return json.loads(sys.stdin.buffer.read(size))


def send(**message):
    body = json.dumps(message).encode()
    sys.stdout.buffer.write(b'Content-Length: %d\r\n\r\n' % len(body) + body)
    sys.stdout.buffer.flush()


def reply(seq, request, success=True):
    send(seq=seq, type='response', command=request['command'],
         request_seq=request['seq'], success=success)


def mi():
    """Interleave a stop and target output with a command's result."""
    for line in sys.stdin:
        token, command = line.strip().split('-', 1)
        assert token.isdecimal()
        if command == 'exec-run':
            print('9999^error,msg="unrelated"')
            print('*stopped,reason="signal-received",thread-id="1",'
                  'signal-name="SIGFPE",signal-meaning="Arithmetic exception"')
            print(r'@"first\012"')
            print('unframed output\r')
            print(token + '^running', flush=True)
        elif command == 'exec-continue':
            print(token + '^running')
            print('*stopped,reason="exited-signalled",signal-name="SIGFPE"', flush=True)
        elif command == 'gdb-exit':
            print(token + '^exit', flush=True)
            return
        else:
            print(token + '^done', flush=True)


def lldb():
    init = receive()
    assert init['command'] == 'initialize'
    reply(100, init)
    launch = receive()
    assert launch['command'] == 'launch'
    args = launch['arguments']
    assert 'debuggerPath' not in args and 'debugger' not in args
    assert args['sourceMap'][0][0] == '/landin-library/core'
    if args.get('refuse'):
        reply(101, launch, False)
        return
    reply(101, launch)
    send(seq=102, type='request', command='runInTerminal', arguments={'args': ['one', 'two']})
    answer = receive()
    assert answer['type'] == 'response' and answer['request_seq'] == 102
    assert answer['seq'] > launch['seq'] and answer['body']['processId'] == 42
    # Output arriving during a private stack inquiry must follow the
    # stop, with the original thread and the editor's sequence numbers.
    send(seq=103, type='event', event='stopped', body=dict(threadId=1, reason='step'))
    trace = receive()
    assert trace['command'] == 'stackTrace' and trace['arguments'] == {'threadId': 1, 'levels': 1}
    send(seq=104, type='event', event='output', body=dict(category='stdout', output='queued'))
    reply(105, trace)
    cancel = receive()
    assert cancel['command'] == 'cancel' and cancel['arguments'] == {'requestId': 7}
    reply(106, cancel, False)
    # End unexpectedly. The editor must still be able to disconnect.


if __name__ == '__main__':
    if sys.argv[1:] == ['--interpreter=mi3', '-q', '-nx']:
        mi()
    else:
        lldb()
