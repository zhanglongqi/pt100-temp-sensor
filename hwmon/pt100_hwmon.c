// SPDX-License-Identifier: GPL-2.0-only
#include <linux/atomic.h>
#include <linux/fs.h>
#include <linux/hwmon.h>
#include <linux/miscdevice.h>
#include <linux/module.h>
#include <linux/uaccess.h>

#define PT100_OFFLINE INT_MIN

static atomic_t writer_open = ATOMIC_INIT(0);
static atomic_t temperature_mc = ATOMIC_INIT(PT100_OFFLINE);
static struct device *pt100_hwmon_dev;

static int pt100_open(struct inode *inode, struct file *file)
{
	if (!(file->f_mode & FMODE_WRITE))
		return -EACCES;
	if (atomic_cmpxchg(&writer_open, 0, 1))
		return -EBUSY;
	return 0;
}

static int pt100_release(struct inode *inode, struct file *file)
{
	atomic_set(&temperature_mc, PT100_OFFLINE);
	atomic_set_release(&writer_open, 0);
	return 0;
}

static ssize_t pt100_write(struct file *file, const char __user *buffer, size_t count,
			   loff_t *offset)
{
	char input[16];
	int value, ret;

	if (!count || count >= sizeof(input))
		return -EINVAL;
	if (copy_from_user(input, buffer, count))
		return -EFAULT;
	if (memchr(input, '\0', count))
		return -EINVAL;
	input[count] = '\0';

	if (sysfs_streq(input, "offline")) {
		value = PT100_OFFLINE;
	} else {
		ret = kstrtoint(input, 10, &value);
		if (ret)
			return ret;
		/* The Modbus register is a signed 16-bit value in tenths of a degree. */
		if (value < -3276800 || value > 3276700)
			return -ERANGE;
	}

	atomic_set(&temperature_mc, value);
	return count;
}

static const struct file_operations pt100_fops = {
    .owner = THIS_MODULE,
    .open = pt100_open,
    .release = pt100_release,
    .write = pt100_write,
};

static struct miscdevice pt100_misc = {
    .minor = MISC_DYNAMIC_MINOR,
    .name = "pt100",
    .fops = &pt100_fops,
    .mode = 0600,
};

static umode_t pt100_visible(const void *data, enum hwmon_sensor_types type, u32 attr, int channel)
{
	return 0444;
}

static int pt100_read(struct device *dev, enum hwmon_sensor_types type, u32 attr, int channel,
		      long *value)
{
	int sample = atomic_read(&temperature_mc);

	if (sample == PT100_OFFLINE)
		return -ENODATA;
	*value = sample;
	return 0;
}

static const struct hwmon_ops pt100_ops = {
    .is_visible = pt100_visible,
    .read = pt100_read,
};

static const struct hwmon_channel_info *const pt100_channels[] = {
    HWMON_CHANNEL_INFO(temp, HWMON_T_INPUT), NULL};

static const struct hwmon_chip_info pt100_chip = {
    .ops = &pt100_ops,
    .info = pt100_channels,
};

static int __init pt100_init(void)
{
	int ret = misc_register(&pt100_misc);

	if (ret)
		return ret;

	pt100_hwmon_dev = hwmon_device_register_with_info(pt100_misc.this_device, "pt100", NULL,
							  &pt100_chip, NULL);
	if (IS_ERR(pt100_hwmon_dev)) {
		misc_deregister(&pt100_misc);
		return PTR_ERR(pt100_hwmon_dev);
	}
	return 0;
}

static void __exit pt100_exit(void)
{
	hwmon_device_unregister(pt100_hwmon_dev);
	misc_deregister(&pt100_misc);
}

module_init(pt100_init);
module_exit(pt100_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("PT100 Modbus userspace bridge for Linux hwmon");
