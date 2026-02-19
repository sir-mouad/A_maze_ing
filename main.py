from mlx import Mlx


def on_key(key, param):
    mlx, mlx_ptr = param
    if key == ord("q"):
        mlx.mlx_loop_exit(mlx_ptr)


def main():
    mlx = Mlx()
    mlx_ptr = mlx.mlx_init()
    win_ptr = mlx.mlx_new_window(mlx_ptr, 1800, 1600, "MLX Instructions")
    mlx.mlx_key_hook(win_ptr, on_key, (mlx, mlx_ptr))
    mlx.mlx_loop(mlx_ptr)
    mlx.mlx_destroy_window(mlx_ptr, win_ptr)
    mlx.mlx_release(mlx_ptr)


if __name__ == "__main__":
    main()
